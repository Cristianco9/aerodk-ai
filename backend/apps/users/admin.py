from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class AeroDKUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("AeroDK access", {"fields": ("role",)}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("AeroDK access", {"fields": ("role",)}),)
