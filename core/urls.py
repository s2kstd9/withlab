from django.urls import path
from . import views

urlpatterns = [
    path('', views.home_view, name='home'),
    path('signup/', views.signup_view, name='signup'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.profile_view, name='profile'),
    path('account/delete/', views.delete_account_view, name='delete_account'),
    
    path('shop/', views.shop_list_view, name='shop_list'),
    path('shop/product/<int:pk>/', views.product_detail_view, name='product_detail'),
    path('shop/product/<int:pk>/buy/', views.purchase_product_view, name='purchase_product'),
    
    path('labs/', views.lab_list_view, name='lab_list'),
    path('labs/create/', views.lab_create_view, name='lab_create'),
    path('labs/<int:pk>/', views.lab_detail_view, name='lab_detail'),
    path('labs/<int:pk>/toggle-public/', views.lab_toggle_public_view, name='lab_toggle_public'),
    path('labs/<int:pk>/join/', views.lab_join_view, name='lab_join'),
    path('labs/<int:pk>/request-sale-approval/', views.lab_request_sale_approval_view, name='lab_request_sale_approval'),
    path('member/<int:member_pk>/<str:action>/', views.lab_member_manage_view, name='lab_member_manage'),
    
    path('labs/<int:lab_pk>/contribution/add/', views.contribution_create_view, name='contribution_create'),
    path('contribution/<int:pk>/approve/', views.contribution_approve_view, name='contribution_approve'),
    
    path('labs/<int:lab_pk>/oem/request/', views.oem_request_create_view, name='oem_request_create'),
    
    # Visual Admin Management Views (Non-conflicting URL path: /univ-admin/manage/)
    path('univ-admin/manage/', views.custom_admin_view, name='custom_admin'),
    path('univ-admin/product/create/', views.admin_product_create_view, name='admin_product_create'),
    path('univ-admin/product/<int:pk>/approve-sale/', views.admin_approve_product_sale_view, name='admin_approve_product_sale'),
    path('univ-admin/oem/<int:pk>/update/', views.admin_oem_update_view, name='admin_oem_update'),
]
