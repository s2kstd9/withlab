from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, Category, Product, Lab, LabMember, OemRequest, Contribution, EquityHistory, Order, OrderItem, ProfitSettlement, ProfitPayout

@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ('Platform RBAC Role & Extra', {'fields': ('role', 'bio', 'bank_account', 'avatar_url')}),
    )
    list_display = ('username', 'email', 'role', 'is_staff', 'is_superuser')
    list_filter = ('role', 'is_staff', 'is_superuser')

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}

@admin.register(Lab)
class LabAdmin(admin.ModelAdmin):
    list_display = ('title', 'owner', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('title', 'description', 'owner__username')

@admin.register(LabMember)
class LabMemberAdmin(admin.ModelAdmin):
    list_display = ('lab', 'user', 'status', 'joined_at')
    list_filter = ('status',)

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'product_type', 'price', 'cost_price', 'oem_cost_per_unit', 'platform_fee_rate', 'is_active')
    list_filter = ('product_type', 'category', 'is_active')

@admin.register(OemRequest)
class OemRequestAdmin(admin.ModelAdmin):
    list_display = ('id', 'lab', 'requester', 'batch_quantity', 'status', 'estimated_material_cost', 'estimated_production_cost', 'updated_at')
    list_filter = ('status',)

@admin.register(Contribution)
class ContributionAdmin(admin.ModelAdmin):
    list_display = ('title', 'lab', 'researcher', 'type', 'equity_share', 'is_approved', 'created_at')
    list_filter = ('type', 'is_approved')

@admin.register(EquityHistory)
class EquityHistoryAdmin(admin.ModelAdmin):
    list_display = ('lab', 'user', 'granted_equity', 'granted_at', 'reason')
    readonly_fields = ('lab', 'user', 'granted_equity', 'granted_at', 'reason')

    def has_add_permission(self, request):
        return False # Append-Only / Immutable Audit Log

    def has_delete_permission(self, request, obj=None):
        return False # Immutable

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'total_amount', 'status', 'created_at')

@admin.register(ProfitSettlement)
class ProfitSettlementAdmin(admin.ModelAdmin):
    list_display = ('id', 'lab', 'product', 'quantity_sold', 'total_revenue', 'raw_cost', 'oem_cost', 'platform_fee', 'net_profit', 'created_at')

@admin.register(ProfitPayout)
class ProfitPayoutAdmin(admin.ModelAdmin):
    list_display = ('settlement', 'user', 'equity_share', 'payout_amount', 'created_at')
