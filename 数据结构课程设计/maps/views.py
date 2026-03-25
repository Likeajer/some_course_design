# maps/views.py

import json
from django.http             import JsonResponse
from django.shortcuts        import render
from django.core.serializers import serialize
from django.db.models        import F, FloatField, ExpressionWrapper
from django.db.models.expressions import RawSQL

from maps.models import Road, Building, POI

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