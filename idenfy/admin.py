from django.contrib import admin

from rmis.idenfy.models import IdenfyVerification


@admin.register(IdenfyVerification)
class IdenfyVerificationAdmin(admin.ModelAdmin):
    pass
