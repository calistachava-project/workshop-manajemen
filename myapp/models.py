from django.db import models

# Model Unit
class Unit(models.Model):
    Unit_ID = models.IntegerField(primary_key=True)
    Category = models.CharField(max_length=100, default="UNKNOWN")
    Brand = models.CharField(max_length=100, default="UNKNOWN")
    Model = models.CharField(max_length=100, default="UNKNOWN")
    Serial_Number = models.CharField(max_length=100, default="UNKNOWN")
    Manufacturing_Year = models.IntegerField(default=0)
    Site = models.CharField(max_length=50, default="UNKNOWN")
    Hourmeter = models.FloatField(default=0)
    Kilometer = models.FloatField(default=0)

    def __str__(self):
        return f"{self.Brand} {self.Model}"


# Model Maintenance
class Maintenance(models.Model):
    date_in = models.DateField()
    work_order = models.CharField(max_length=100)
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE)
    location = models.CharField(max_length=100)
    code = models.CharField(max_length=100)
    problem = models.TextField()
    job_description = models.TextField()
    hm = models.PositiveIntegerField(null=True, blank=True)
    km = models.PositiveIntegerField(null=True, blank=True)
    date_finish = models.DateField(null=True, blank=True)
    mechanic = models.CharField(max_length=100)
    plan_hm_pre = models.PositiveIntegerField(null=True, blank=True)
    reference = models.CharField(max_length=50)

    def __str__(self):
        return f"{self.work_order} - {self.unit.Unit_ID}"
