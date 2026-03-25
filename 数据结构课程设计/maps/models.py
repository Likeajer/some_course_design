# maps/models.py
from django.contrib.gis.db import models

class Road(models.Model):
    kind               = models.CharField(max_length=50)
    name               = models.CharField(max_length=200, blank=True, null=True)
    geom               = models.LineStringField(srid=4326)
    ideal_speed        = models.FloatField(default=60.0)   # 理想速度，单位 km/h
    congestion_factor  = models.FloatField(default=1.0)    # 拥挤度，(0,1] 之间

    @property
    def real_speed(self):
        return self.ideal_speed * self.congestion_factor

    def __str__(self):
        return self.name or str(self.id)

class Building(models.Model):
    id            = models.BigIntegerField(primary_key=True)
    name          = models.CharField(max_length=200, blank=True, null=True)
    building_type = models.CharField(max_length=100, blank=True, null=True)  # 新增
    geom          = models.MultiPolygonField(srid=4326)

    def __str__(self):
        return self.name or str(self.id)

class POI(models.Model):
    name     = models.CharField(max_length=100, blank=True, null=True)
    category = models.CharField(max_length=50,  blank=True, null=True)
    geom     = models.PointField(srid=4326)

    def __str__(self):
        return f"{self.name} ({self.category})"