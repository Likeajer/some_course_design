# maps/views.py

import json
import math
import heapq
from django.http import JsonResponse
from django.shortcuts import render
from django.core.serializers import serialize
from django.db.models import F, FloatField, ExpressionWrapper,Func, Value
from django.db.models.expressions import RawSQL
from django.contrib.gis.geos import Point, LineString, Polygon
from datetime import datetime
from math import radians, sin, cos, atan2, sqrt

from maps.models import Road, Building, POI

# ───────────── 允许的道路类型表 ─────────────
_KIND_TABLE = {
    "car": [
        "motorway","motorway_link","trunk","trunk_link",
        "primary","primary_link","secondary","secondary_link",
        "tertiary","tertiary_link","residential","living_street",
        "service","road","unclassified"
    ],
    "bike": [
        # 自行车专用道路
        "cycleway","path","track",
        # 可以骑行的一般道路
        "residential","service","unclassified","road",
        # 添加主要连接道路（现实中很多城市允许自行车使用这些道路）
        "primary","secondary","tertiary",
        "primary_link","secondary_link","tertiary_link",
        # 慢行道路
        "living_street"
    ],
    "walk": [
        # 步行专用道路
        "footway","pedestrian","steps","path","platform",
        # 可以步行的一般道路
        "residential","service","living_street",
        # 添加主要连接道路（行人通常可以在人行道上通行）
        "primary","secondary","tertiary",
        "primary_link","secondary_link","tertiary_link",
        # 其他可通行道路
        "unclassified","road"
    ],
}

_SPEED_LIMITS = {
    "car": None,  # 汽车使用道路本身的速度限制  
    "bike": 15,   # 自行车最高15km/h
    "walk": 5,    # 步行最高5km/h
}

def allowed_kinds(transport: str):
    """返回当前交通方式可用的道路 kind 列表"""
    return _KIND_TABLE.get(transport, _KIND_TABLE["car"])

def get_transport_speed(transport, road):
    """根据交通方式和道路获取实际速度(km/h)"""
    road_speed = road.ideal_speed * road.congestion_factor
    
    speed_limit = _SPEED_LIMITS.get(transport)
    
    if speed_limit is None:
        return road_speed
    else:
        return min(road_speed, speed_limit)


def _make_point_wkt(lat: float, lng: float) -> str:
    """返回 'POINT(lat lng)' — 先纬度，后经度（符合 MySQL 8.0 的 4326 轴顺序）"""
    return f"POINT({lat} {lng})"

def _key(lat, lng, p=6):
    """把 (lat, lng) 统一四舍五入到 p 位小数 —— 作为 dict / set 的 key"""
    return (round(lat, p), round(lng, p))



def home(request):
    return render(request, 'partials/home_body.html')

def geojson_api(request, layer):
    # 1. 读 bbox
    bbox = request.GET.get('bbox')
    if not bbox:
        return JsonResponse({'error': 'missing bbox'}, status=400)
    try:
        minx, miny, maxx, maxy = map(float, bbox.split(','))
    except ValueError:
        return JsonResponse({'error': 'invalid bbox'}, status=400)

    # 2. 模型 & 字段列表（注意这里用 computed_speed）
    model_map = {
        'roads':     (Road,     ('kind','name','ideal_speed','congestion_factor','computed_speed')),
        'buildings': (Building, ('name',)),
        'pois':      (POI,      ('name',)),
    }
    entry = model_map.get(layer)
    if not entry:
        return JsonResponse({'error': 'unknown layer'}, status=404)
    Model, fields = entry

    # 3. 拿到 geom_field
    geom_field = Model._meta.get_field('geom')

    # 4. 拼 WKT + RawSQL
    wkt = (
        f"POLYGON(({miny} {minx},"
               f"{maxy} {minx},"
               f"{maxy} {maxx},"
               f"{miny} {maxx},"
               f"{miny} {minx}))"
    )
    bbox_expr = RawSQL(
        "ST_GeomFromText(%s, 4326)",
        (wkt,),
        output_field=geom_field
    )

    # 5. 构造 QuerySet
    qs = Model.objects.filter(geom__intersects=bbox_expr)
    if layer == 'roads':
        qs = qs.annotate(
            computed_speed=ExpressionWrapper(
                F('ideal_speed') * F('congestion_factor'),
                output_field=FloatField()
            )
        )

    # 6. 序列化
    geojson_str = serialize(
        'geojson', qs,
        geometry_field='geom',
        fields=fields,
        srid=4326,
    )
    geojson = json.loads(geojson_str)

    # 7. 重命名 computed_speed → real_speed
    if layer == 'roads':
        for feat in geojson.get('features', []):
            feat['properties']['real_speed'] = feat['properties'].pop('computed_speed', None)

    return JsonResponse(geojson, safe=False)


def navigation_api(request):
    """导航API，提供路径规划功能"""
    # 获取参数
    start_id = request.GET.get('start_id')
    end_id = request.GET.get('end_id')
    waypoints = request.GET.getlist('waypoint_id')
    strategy = request.GET.get('strategy', 'time')
    transport = request.GET.get('transport', 'car')

    print(f"导航请求: 起点={start_id}, 终点={end_id}, 策略={strategy}, 交通工具={transport}")

    # 验证参数
    if not start_id or not end_id:
        return JsonResponse({'error': '必须提供起点和终点'}, status=400)

    try:
        # 获取起点和终点坐标
        start_coords = get_location_coords(start_id)
        end_coords = get_location_coords(end_id)
        
        print(f"解析坐标 - 起点: {start_coords}, 终点: {end_coords}")
        
        if not start_coords or not end_coords:
            return JsonResponse({'error': '无法解析起点或终点坐标'}, status=400)
        
        # 执行路径规划
        path, distance, time = find_path_improved(start_coords, end_coords, waypoints, strategy, transport)
        
        if not path:
            return JsonResponse({'error': '无法找到从起点到终点的路径'}, status=404)
        
        print(f"找到路径: {len(path)}个道路段, 总距离={distance}米, 总时间={time}秒")
        
        # 将结果转换为GeoJSON
        features = []
        for road_id in path:
            try:
                road = Road.objects.get(id=road_id)
                # 计算该道路在当前交通方式下的实际速度
                actual_speed = get_transport_speed(transport, road)
                
                features.append({
                    'type': 'Feature',
                    'geometry': json.loads(road.geom.geojson),
                    'properties': {
                        'id': road.id,
                        'name': road.name or '未命名道路',
                        'congestion_factor': road.congestion_factor,
                        'ideal_speed': road.ideal_speed,
                        'actual_speed': actual_speed,  # 显示实际使用的速度
                        'transport': transport
                    }
                })
            except Road.DoesNotExist:
                print(f"警告: 道路ID {road_id} 不存在")
                continue
        
        distance_km = distance / 1000.0
        time_minutes = time / 60.0
        
        # 计算平均速度
        avg_speed = (distance_km / (time / 3600.0)) if time > 0 else 0

        result = {
            'type': 'FeatureCollection',
            'features': features,
            'summary': {
                'distance': distance,
                'time': time,
                'distance_km': distance_km,
                'time_minutes': time_minutes,
                'avg_speed_kmh': avg_speed,  # 添加平均速度显示
                'strategy': strategy,
                'transport': transport,
                'speed_limit': _SPEED_LIMITS.get(transport, '无限制')  # 显示速度限制
            }
        }
        return JsonResponse(result, safe=False)
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"路径规划出错: {str(e)}")
        return JsonResponse({'error': f'路径规划错误: {str(e)}'}, status=500)
    
def get_location_coords(location_id):
    """获取位置坐标，总是返回 (lat, lng)。自动判断 x / y 谁是经纬度。"""
    try:
        # ① 字符串 “lat,lng” 直接进来
        if ',' in str(location_id):
            lat, lng = map(float, str(location_id).split(','))
            return (lat, lng)

        # ② 数据库里找 POI / Building
        location = POI.objects.filter(id=location_id).first() \
                   or Building.objects.filter(id=location_id).first()
        if not location or not location.geom:
            return None

        # ---- 坐标抽取 ----
        if hasattr(location.geom, 'x') and hasattr(location.geom, 'y'):
            x, y = location.geom.x, location.geom.y
        elif hasattr(location.geom, 'coords') and location.geom.coords:
            coord = location.geom.coords[0] if isinstance(location.geom.coords[0], tuple) else location.geom.coords
            x, y = coord  # x, y 可能是经纬，也可能反了
        else:
            return None

        # ---- 智能判别经纬度顺序 ----
        # 经度范围 [-180, 180]，纬度范围 [-90, 90]
        if abs(x) > 90 and abs(y) <= 90:          # x 是经度，y 是纬度
            lng, lat = x, y
        elif abs(y) > 90 and abs(x) <= 90:        # y 是经度，x 是纬度
            lng, lat = y, x
        else:                                     # 数据异常，默认按 (x=lng, y=lat) 处理
            lng, lat = x, y

        return (lat, lng)

    except Exception as e:
        print(f"解析位置坐标失败: {e}")
        return None

    

def search_location(request):
    """搜索地点API"""
    query = request.GET.get('q', '')
    if not query or len(query) < 2:
        return JsonResponse({'results': []})
    
    results = []
    
    try:
        # 搜索POI
        pois = POI.objects.filter(name__icontains=query)[:5]
        for poi in pois:
            if poi.geom:
                results.append({
                    'id': poi.id,
                    'name': poi.name,
                    'type': 'poi',
                    'location': json.loads(poi.geom.geojson)
                })
        
        # 搜索建筑物
        buildings = Building.objects.filter(name__icontains=query)[:5]
        for building in buildings:
            if building.geom:
                results.append({
                    'id': building.id,
                    'name': building.name,
                    'type': 'building',
                    'location': json.loads(building.geom.geojson)
                })
    
    except Exception as e:
        print(f"搜索地点失败: {str(e)}")
    
    return JsonResponse({'results': results})



    
def build_full_network(transport):
    """
    不裁剪 bbox，直接把数据库中允许相应交通方式的所有道路
    构造成邻接表：node=(lat,lng) → [(neighbor, road_data), ...]
    """
    # 可按 transport 过滤；测试阶段全取
    roads = Road.objects.filter(kind__in=allowed_kinds(transport))
    network = {}

    for road in roads:
        try:
            coords = road.geom.coords
            if len(coords) < 2:
                continue

            # 计算整条路段距离
            distance = 0.0
            for i in range(len(coords) - 1):
                lat1, lon1 = coords[i][1], coords[i][0]
                lat2, lon2 = coords[i + 1][1], coords[i + 1][0]
                distance += calculate_distance((lat1, lon1), (lat2, lon2))

            speed_kmh = get_transport_speed(transport, road)
            speed_ms = max(speed_kmh * 1000 / 3600, 0.5)  # 最低0.5m/s防止除零
            time_sec = distance / speed_ms

            road_data = {
                "road_id":  road.id,
                "distance": distance,
                "time":     time_sec,
            }

            # 双向连边，节点始终 (lat, lng)
            for i in range(len(coords) - 1):
                lat1, lon1 = coords[i][1], coords[i][0]
                lat1, lon1 = coords[i][1], coords[i][0]

                n1 = _key(lat1, lon1)
                n2 = _key(lat2, lon2)

                network.setdefault(n1, []).append((n2, road_data))
                network.setdefault(n2, []).append((n1, road_data))

        except Exception as e:
            print(f"处理道路 {road.id} 出错: {e}")

    print(f"全网构建完成：{len(roads)} 条道路，{len(network)} 个节点")
    return network




def astar_shortest_path(start_node, end_node, strategy, transport):
    """
    在全网 network 上跑 A*。
    • start_node / end_node  = (lat, lng)
    • strategy = 'distance' 或 'time'
    """
    start_node = _key(*start_node)
    end_node   = _key(*end_node)

    network = build_full_network(transport)
    if start_node not in network or end_node not in network:
        print("起点或终点不在网络中")
        return [], 0, 0

    def haversine(p1, p2):
        lat1, lon1, lat2, lon2 = map(math.radians, (*p1, *p2))
        dlat, dlon = lat2 - lat1, lon2 - lon1
        a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
        return 6371000 * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    def h(node):
        dist = haversine(node, end_node)
        return dist if strategy == "distance" else dist / 11.1   # 40 km/h ≈ 11.1 m/s

    open_heap = [(h(start_node), 0, start_node)]
    g_score   = {start_node: 0}
    came_from = {}

    while open_heap:
        _, g_cur, current = heapq.heappop(open_heap)
        if current == end_node:
            break

        for neighbor, rd in network.get(current, []):
            cost = rd["distance"] if strategy == "distance" else rd["time"]
            tentative = g_cur + cost
            if tentative < g_score.get(neighbor, float("inf")):
                g_score[neighbor] = tentative
                f = tentative + h(neighbor)
                came_from[neighbor] = (current, rd["road_id"])
                heapq.heappush(open_heap, (f, tentative, neighbor))
    else:
        print("A* 未找到路径")
        return [], 0, 0

    # 回溯
    path, total_d, total_t = [], 0, 0
    node = end_node
    while node in came_from:
        prev, rid = came_from[node]
        path.append(rid)
        # 再抓一次边属性
        for nbr, rd in network[prev]:
            if nbr == node and rd["road_id"] == rid:
                total_d += rd["distance"]
                total_t += rd["time"]
                break
        node = prev

    path.reverse()
    print(f"找到路径，共 {len(path)} 条道路")
    return path, total_d, total_t

def find_path_improved(start_coords, end_coords, waypoints, strategy, transport):
    """
    处理途径点，分段调用 astar_shortest_path。
    """
    processed_wps = [get_location_coords(w) for w in waypoints if get_location_coords(w)]
    nodes = [find_nearest_road_node_improved(start_coords)]
    nodes += [find_nearest_road_node_improved(wp) for wp in processed_wps]
    nodes += [find_nearest_road_node_improved(end_coords)]

    if None in nodes:
        print("至少有一个节点没有道路吸附")
        return [], 0, 0

    full_path, total_d, total_t = [], 0, 0
    for a, b in zip(nodes[:-1], nodes[1:]):
        seg_path, d, t = astar_shortest_path(a, b, strategy, transport)
        if not seg_path:
            return [], 0, 0        # 任一段失败则整体失败
        full_path.extend(seg_path)
        total_d += d
        total_t += t

    return full_path, total_d, total_t



def build_simplified_network(start_node, end_node, transport):
    start_lat, start_lng = start_node
    end_lat,   end_lng   = end_node
    margin = 0.01  # ≈1 km

    # ── 1. 计算包围框 ─────────────────────────────────────
    min_lat = min(start_lat, end_lat) - margin
    max_lat = max(start_lat, end_lat) + margin
    min_lng = min(start_lng, end_lng) - margin
    max_lng = max(start_lng, end_lng) + margin

    bbox_wkt = (
        f"POLYGON(({min_lat} {min_lng},"
        f"{min_lat} {max_lng},"
        f"{max_lat} {max_lng},"
        f"{max_lat} {min_lng},"
        f"{min_lat} {min_lng}))"
    )

    geom_field = Road._meta.get_field("geom")
    bbox_expr  = RawSQL(
        "ST_GeomFromText(%s, 4326)",
        (bbox_wkt,),
        output_field=geom_field
    )

    try:
        roads = Road.objects.filter(
            geom__bboverlaps=bbox_expr,
            kind__in=allowed_kinds(transport))
        print(f"找到 {roads.count()} 条道路")

        network = {}

        for road in roads:
            try:
                coords = road.geom.coords
                if not coords or len(coords) < 2:
                    continue

                # 计算道路长度
                distance = 0.0
                for i in range(len(coords) - 1):
                    lat1, lon1 = coords[i][1], coords[i][0]
                    lat2, lon2 = coords[i + 1][1], coords[i + 1][0]
                    distance += calculate_distance((lat1, lon1), (lat2, lon2))

                speed_kmh = road.ideal_speed * road.congestion_factor
                speed_ms  = max(speed_kmh * 1000 / 3600, 10)
                time_sec  = distance / speed_ms

                road_data = {
                    "road_id": road.id,
                    "distance": distance,
                    "time": time_sec,
                }

                # 把每段两端节点加入网络 (lat, lng)
                for i in range(len(coords) - 1):
                    n1 = (coords[i][1],     coords[i][0])
                    n2 = (coords[i + 1][1], coords[i + 1][0])

                    network.setdefault(n1, []).append((n2, road_data))
                    network.setdefault(n2, []).append((n1, road_data))

            except Exception as e:
                print(f"处理道路 {road.id} 出错：{e}")

        print(f"网络构建完成，共 {len(network)} 个节点")
        return network

    except Exception as e:
        print(f"构建网络失败：{e}")
        return {}




def _find_path_segment(start_node, end_node, strategy, transport):
    """计算从起点到终点的一段路径"""
    print(f"计算路径段: 起点={start_node}, 终点={end_node}, 策略={strategy}, 交通方式={transport}")
    
    # 获取道路网络
    road_network = build_road_network(transport)
    
    # 检查起点和终点是否在网络中
    if start_node not in road_network:
        print(f"警告: 起点 {start_node} 不在道路网络中")
        # 找到最近的网络节点
        nearest_node = None
        min_distance = float('inf')
        for node in road_network.keys():
            dist = calculate_distance(start_node, node)
            if dist < min_distance:
                min_distance = dist
                nearest_node = node
        if nearest_node:
            print(f"使用距离起点最近的网络节点: {nearest_node}, 距离={min_distance}米")
            start_node = nearest_node
        else:
            print("无法找到距离起点最近的网络节点")
            return [], 0, 0
    
    if end_node not in road_network:
        print(f"警告: 终点 {end_node} 不在道路网络中")
        # 找到最近的网络节点
        nearest_node = None
        min_distance = float('inf')
        for node in road_network.keys():
            dist = calculate_distance(end_node, node)
            if dist < min_distance:
                min_distance = dist
                nearest_node = node
        if nearest_node:
            print(f"使用距离终点最近的网络节点: {nearest_node}, 距离={min_distance}米")
            end_node = nearest_node
        else:
            print("无法找到距离终点最近的网络节点")
            return [], 0, 0
    
    # 使用A*算法计算路径
    open_set = []
    closed_set = set()
    came_from = {}
    
    # 对于每个节点，g_score[n]是从起点到节点n的已知最低成本路径
    g_score = {start_node: 0}
    
    # 对于每个节点，f_score[n] = g_score[n] + h(n)，h是启发式函数
    f_score = {start_node: heuristic(start_node, end_node, strategy)}
    
    # 将起点添加到开放集
    import hashlib
    # 使用哈希值作为节点ID，避免浮点数比较问题
    node_id = hashlib.md5(str(start_node).encode()).hexdigest()
    heapq.heappush(open_set, (f_score[start_node], node_id, start_node))
    
    iterations = 0
    max_iterations = 10000  # 防止无限循环
    
    while open_set and iterations < max_iterations:
        iterations += 1
        _, _, current = heapq.heappop(open_set)
        
        if iterations % 1000 == 0:
            print(f"A*算法迭代次数: {iterations}, 开放集大小: {len(open_set)}, 当前节点: {current}")
        
        if current == end_node:
            # 到达终点，重建路径
            print(f"找到路径，总迭代次数: {iterations}")
            path = reconstruct_path(came_from, current)
            return calculate_path_metrics(path, road_network, strategy)
        
        closed_set.add(current)
        
        # 检查所有邻居
        if current not in road_network:
            print(f"警告: 当前节点 {current} 不在网络中，跳过")
            continue
            
        for neighbor, road_id in road_network[current]:
            if neighbor in closed_set:
                continue
                
            # 根据策略计算代价
            try:
                road = Road.objects.get(id=road_id)
                if strategy == 'distance':
                    cost = road.geom.length  # 使用道路长度作为代价
                else:  # strategy == 'time'
                    # 使用时间作为代价：距离/速度
                    speed = road.ideal_speed * road.congestion_factor  # km/h
                    # 转换为m/s: km/h * 1000 / 3600
                    speed_ms = speed * 1000 / 3600
                    cost = road.geom.length / speed_ms if speed_ms > 0 else float('inf')
            except Exception as e:
                print(f"计算道路ID={road_id}代价时出错: {str(e)}, 使用默认较大代价")
                # 使用默认代价
                cost = 1000
            
            # 计算从起点通过当前节点到邻居的代价
            tentative_g_score = g_score[current] + cost
            
            if neighbor not in g_score or tentative_g_score < g_score[neighbor]:
                # 这是一条更好的路径
                came_from[neighbor] = (current, road_id)
                g_score[neighbor] = tentative_g_score
                f_score[neighbor] = g_score[neighbor] + heuristic(neighbor, end_node, strategy)
                
                # 将邻居添加到开放集
                neighbor_id = hashlib.md5(str(neighbor).encode()).hexdigest()
                heapq.heappush(open_set, (f_score[neighbor], neighbor_id, neighbor))
    
    if iterations >= max_iterations:
        print(f"警告: A*算法达到最大迭代次数 {max_iterations}，搜索中止")
    else:
        print("未找到路径，开放集为空")
    
    # 没有找到路径
    return [], 0, 0

def calculate_distance(point1, point2):
    """计算两点之间的距离（米）"""
    # 使用哈弗辛公式计算地球表面上两点之间的距离
    lat1, lon1 = point1
    lat2, lon2 = point2
    
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat/2) * math.sin(dlat/2) + 
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * 
         math.sin(dlon/2) * math.sin(dlon/2))
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    distance = 6371000 * c  # 地球半径约6371公里，结果为米
    return distance


def extract_coordinates(geom):
    """从几何对象中提取坐标"""
    if hasattr(geom, 'x') and hasattr(geom, 'y'):
        # Point类型
        return (geom.y, geom.x)  # 返回(lat, lng)
    elif hasattr(geom, 'coords'):
        # LineString或Polygon类型
        coords = geom.coords
        # 取第一个坐标
        if coords:
            if isinstance(coords[0], tuple):
                # LineString: coords是坐标元组的列表
                return (coords[0][1], coords[0][0])  # 返回(lat, lng)
            else:
                # 可能是单个坐标
                return (coords[1], coords[0])  # 返回(lat, lng)
    
    # 无法提取坐标
    raise ValueError(f"无法从几何对象中提取坐标: {geom}")


def heuristic(node, goal, strategy):
    """A*算法的启发式函数"""
    # 使用直线距离作为启发式
    lat1, lon1 = node
    lat2, lon2 = goal
    
    # 使用哈弗辛公式计算两点之间的距离
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat/2) * math.sin(dlat/2) + 
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * 
         math.sin(dlon/2) * math.sin(dlon/2))
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    distance = 6371000 * c  # 地球半径约6371公里，结果为米
    
    # 对于非常近的点，稍微降低启发式值，增加探索邻近节点的可能性
    if distance < 100:  # 100米以内
        distance *= 0.8  # 降低启发式值，鼓励算法探索更多路径
    
    if strategy == 'distance':
        return distance
    else:  # strategy == 'time'
        # 假设理想情况下平均速度为40km/h
        avg_speed = 40 * 1000 / 3600  # 转换为m/s
        return distance / avg_speed


def find_nearest_road_node_improved(coords):
    """
    返回落在网络上的节点 (lat, lng)。
    重点：最终一定是“先纬度、后经度”。
    """
    lat, lng = coords
    print(f"查找最近道路节点: lat={lat}, lng={lng}")

    try:
        # ① 生成符合 MySQL 8.x 的 WKT：POINT(lat lng)
        point_wkt = f"POINT({lat} {lng})"

        # ② 找最近道路（把 WKT 直接拼进 SQL，避免 3055/3617）
        nearest_roads = Road.objects.annotate(
            distance=RawSQL(
                f"ST_Distance(geom, ST_GeomFromText('{point_wkt}', 4326))",
                params=[]
            )
        ).order_by('distance')[:1]

        if not nearest_roads:
            print("附近没有找到道路")
            return None

        road = nearest_roads[0]
        print(f"找到最近道路ID: {road.id}")

        # ③ 在这条道路顶点中找最近的那个 —— 顶点顺序是 (lon, lat)
        min_d = float("inf")
        snap_latlng = None
        for lon,lat_ in road.geom.coords:
            d = calculate_distance((lat, lng), (lat_, lon))
            if d < min_d:
                min_d = d
                snap_latlng = _key(lat_, lon)     # ★ 先纬度、后经度

        print(f"吸附到道路顶点 (lat,lng): {snap_latlng}")
        return snap_latlng

    except Exception as e:
        print(f"查找最近道路节点失败: {e}")
        return None






def build_road_network(transport):
    """构建道路网络
    
    返回一个字典，键为节点坐标，值为邻接节点和对应道路ID的列表
    """
    print(f"构建{transport}交通方式的道路网络")
    network = {}
    
    # 根据交通方式筛选道路
    filters = {}
    if transport == 'bike':
        filters['bike_allowed'] = True
    elif transport == 'walk':
        filters['walk_allowed'] = True
    else:  # car
        filters['car_allowed'] = True
    
    try:
        # 检查字段是否存在
        if hasattr(Road, transport + '_allowed'):
            roads = Road.objects.filter(**filters)
            print(f"根据{transport}过滤后的道路数量: {roads.count()}")
        else:
            # 如果字段不存在，使用所有道路
            print(f"警告: Road模型没有{transport}_allowed字段，使用所有道路")
            roads = Road.objects.all()
            print(f"道路总数: {roads.count()}")
    except Exception as e:
        # 如果字段不存在，使用所有道路
        print(f"警告：根据交通方式过滤道路失败，使用所有道路：{e}")
        roads = Road.objects.filter(kind__in=allowed_kinds(transport))
        print(f"道路总数: {roads.count()}")
    
    road_count = 0
    edge_count = 0
    
    for road in roads:
        road_count += 1
        # 获取道路的几何数据
        try:
            # 检查几何类型
            if not hasattr(road.geom, 'coords'):
                print(f"警告: 道路ID={road.id}没有坐标属性，跳过")
                continue
                
            coords = road.geom.coords
            
            if not coords or len(coords) < 2:
                print(f"警告: 道路ID={road.id}坐标点数量不足，跳过")
                continue
                
            # 将道路的每个连续节点对添加到网络中
            for i in range(len(coords) - 1):
                # 确保坐标格式一致：(lat, lng)
                if isinstance(coords[i], tuple) and len(coords[i]) >= 2:
                    node1 = (coords[i][1], coords[i][0])  # (lat, lng)
                    node2 = (coords[i+1][1], coords[i+1][0])  # (lat, lng)
                else:
                    # 无法识别的坐标格式
                    print(f"警告: 道路ID={road.id}坐标格式异常，跳过")
                    continue
                
                # 双向添加（除非道路是单向的）
                if node1 not in network:
                    network[node1] = []
                network[node1].append((node2, road.id))
                edge_count += 1
                
                # 检查是否是单向道路
                is_oneway = False
                if hasattr(road, 'oneway'):
                    is_oneway = road.oneway
                
                if not is_oneway:  # 如果不是单向道路
                    if node2 not in network:
                        network[node2] = []
                    network[node2].append((node1, road.id))
                    edge_count += 1
        except Exception as e:
            print(f"警告：处理道路ID={road.id}的几何数据时出错：{e}")
            continue
    
    print(f"道路网络构建完成: {road_count}条道路, {len(network)}个节点, {edge_count}条边")
    return network


def reconstruct_path(came_from, current):
    """重建路径，返回道路ID的列表"""
    path = []
    while current in came_from:
        current, road_id = came_from[current]
        path.append(road_id)
    
    # 路径是从终点到起点的，需要反转
    path.reverse()
    return path
    


def calculate_path_metrics(path, transport):
    """计算路径的总距离和时间"""
    total_distance = 0
    total_time = 0
    
    for road_id in path:
        try:
            road = Road.objects.get(id=road_id)
            coords = road.geom.coords  
            distance = 0.0
            for i in range(len(coords)-1):
                lat1, lon1 = coords[i][1], coords[i][0]
                lat2, lon2 = coords[i+1][1], coords[i+1][0]
                distance += calculate_distance((lat1, lon1), (lat2, lon2))
            
            # 使用正确的速度计算
            speed_kmh = get_transport_speed(transport, road)
            speed_ms = max(speed_kmh * 1000 / 3600, 0.5)
            time = distance / speed_ms
            
            total_distance += distance
            total_time += time
        except Exception as e:
            print(f"警告：计算道路ID={road_id}的指标时出错：{e}")
            continue
    
    return path, total_distance, total_time


def search_nearby(request):
    """搜索附近地点API"""
    try:
        lat = float(request.GET.get('lat'))
        lng = float(request.GET.get('lng'))
        radius = float(request.GET.get('radius', 100))  # 默认100米半径
    except (ValueError, TypeError):
        return JsonResponse({'error': '无效的坐标或半径'}, status=400)
    
    # 使用空间查询搜索附近的POI和建筑物
    point_wkt = f'POINT({lng} {lat})'
    
    # 先搜索POI
    pois = POI.objects.raw(
        """
        SELECT id, name, ST_Distance(
            geom, 
            ST_SetSRID(ST_GeomFromText(%s), 4326)
        ) as distance 
        FROM maps_poi 
        WHERE ST_DWithin(
            geom, 
            ST_SetSRID(ST_GeomFromText(%s), 4326),
            %s / 111319.9  -- 转换米为经纬度（近似）
        )
        ORDER BY distance
        LIMIT 5
        """, [point_wkt, point_wkt, radius]
    )
    
    # 然后搜索建筑物
    buildings = Building.objects.raw(
        """
        SELECT id, name, ST_Distance(
            geom, 
            ST_SetSRID(ST_GeomFromText(%s), 4326)
        ) as distance 
        FROM maps_building 
        WHERE ST_DWithin(
            geom, 
            ST_SetSRID(ST_GeomFromText(%s), 4326),
            %s / 111319.9  -- 转换米为经纬度（近似）
        )
        ORDER BY distance
        LIMIT 5
        """, [point_wkt, point_wkt, radius]
    )
    
    results = []
    
    # 添加POI结果
    for poi in pois:
        results.append({
            'id': poi.id,
            'name': poi.name or '未命名地点',
            'type': 'poi',
            'distance': getattr(poi, 'distance', None),
            'location': json.loads(poi.geom.geojson)
        })
    
    # 添加建筑物结果
    for building in buildings:
        results.append({
            'id': building.id,
            'name': building.name or '未命名建筑',
            'type': 'building',
            'distance': getattr(building, 'distance', None),
            'location': json.loads(building.geom.geojson)
        })
    
    # 如果没有找到任何结果，添加一个自定义坐标点
    if not results:
        results.append({
            'id': f"{lat},{lng}",
            'name': '选定位置',
            'type': 'custom',
            'distance': 0,
            'location': {
                'type': 'Point',
                'coordinates': [lng, lat]
            }
        })
    
    # 按距离排序
    results.sort(key=lambda x: x['distance'] if x['distance'] is not None else float('inf'))
    
    return JsonResponse({'results': results})


def test_basic_response(request):
    """最基础的测试响应"""
    return JsonResponse({
        'message': 'Django服务器工作正常',
        'timestamp': str(datetime.now()),
        'method': request.method,
        'path': request.path,
        'GET_params': dict(request.GET),
    })

def super_simple_debug(request):
    """最简单的调试视图，不执行任何复杂查询"""
    try:
        # 只计算数量，不执行复杂查询
        debug_info = {
            'status': 'ok',
            'message': '调试视图正常工作',
            'timestamp': str(datetime.now()),
            'request_method': request.method,
            'request_path': request.path,
        }
        
        # 安全地检查模型
        try:
            road_count = Road.objects.count()
            debug_info['road_count'] = road_count
            
            # 如果有道路，获取第一条道路的基本信息
            if road_count > 0:
                first_road = Road.objects.first()
                debug_info['first_road_info'] = {
                    'id': first_road.id,
                    'name': first_road.name,
                    'has_geom': first_road.geom is not None,
                }
                
        except Exception as e:
            debug_info['road_count_error'] = str(e)
            
        try:
            poi_count = POI.objects.count()
            debug_info['poi_count'] = poi_count
        except Exception as e:
            debug_info['poi_count_error'] = str(e)
            
        try:
            building_count = Building.objects.count()
            debug_info['building_count'] = building_count
        except Exception as e:
            debug_info['building_count_error'] = str(e)
        
        return JsonResponse(debug_info, indent=2)
        
    except Exception as e:
        import traceback
        return JsonResponse({
            'error': 'super_simple_debug failed',
            'message': str(e),
            'traceback': traceback.format_exc()
        }, status=500)

def minimal_navigation_test(request):
    """最小化的导航测试"""
    try:
        from datetime import datetime
        
        start_id = request.GET.get('start_id', '39.9075,116.3880556')
        end_id = request.GET.get('end_id', '39.9108,116.3974')
        
        # 验证坐标格式
        try:
            start_lat, start_lng = map(float, start_id.split(','))
            end_lat, end_lng = map(float, end_id.split(','))
        except:
            return JsonResponse({'error': '坐标格式错误'}, status=400)
        
        # 检查数据库
        road_count = Road.objects.count()
        
        response = {
            'status': 'ok',
            'message': '最小导航测试',
            'start_coords': [start_lat, start_lng],
            'end_coords': [end_lat, end_lng],
            'road_count': road_count,
            'timestamp': str(datetime.now())
        }
        
        if road_count == 0:
            response['warning'] = '数据库中没有道路数据'
        else:
            response['message'] = '数据库中有道路数据，可以进行导航测试'
        
        return JsonResponse(response, indent=2)
        
    except Exception as e:
        import traceback
        return JsonResponse({
            'error': 'minimal_navigation_test failed',
            'message': str(e),
            'traceback': traceback.format_exc()
        }, status=500)
    

def debug_navigation(request):
    """调试导航功能的简单页面"""
    
    # 检查数据库中的基本数据
    from maps.models import Road, POI, Building
    
    road_count = Road.objects.count()
    poi_count = POI.objects.count()
    building_count = Building.objects.count()
    
    debug_info = {
        'road_count': road_count,
        'poi_count': poi_count,
        'building_count': building_count,
        'message': '调试信息'
    }
    
    # 如果有道路数据，显示第一条道路的信息
    if road_count > 0:
        first_road = Road.objects.first()
        debug_info['first_road'] = {
            'id': first_road.id,
            'name': first_road.name,
            'ideal_speed': first_road.ideal_speed,
            'congestion_factor': first_road.congestion_factor,
            'has_geom': first_road.geom is not None
        }
        
        if first_road.geom:
            debug_info['first_road']['geom_type'] = first_road.geom.geom_type
            if hasattr(first_road.geom, 'coords'):
                debug_info['first_road']['coord_count'] = len(first_road.geom.coords)
    
    # 测试简单的路径规划
    try:
        start_coords = (39.9075, 116.3880556)
        end_coords = (39.9108, 116.3974)
        
        # 查找最近的道路
        if road_count > 0:
            from django.db.models.expressions import RawSQL
            
            nearest_roads = Road.objects.annotate(
                distance=RawSQL(
                    'ST_Distance(geom, ST_SetSRID(ST_MakePoint(%s, %s), 4326))',
                    [start_coords[1], start_coords[0]]  # lng, lat
                )
            ).order_by('distance')[:3]
            
            debug_info['nearest_roads'] = []
            for road in nearest_roads:
                debug_info['nearest_roads'].append({
                    'id': road.id,
                    'name': road.name,
                    'distance': str(getattr(road, 'distance', 'unknown'))
                })
        
        debug_info['path_test'] = '最近道路查找成功'
        
    except Exception as e:
        debug_info['path_test'] = f'路径测试失败: {str(e)}'
    
    # 返回JSON响应便于查看
    return JsonResponse(debug_info, indent=2)