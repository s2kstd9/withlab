from django.urls import path
from . import views

urlpatterns = [
    path('', views.home_view, name='home'),
    path('signup/', views.signup_view, name='signup'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.profile_view, name='profile'),
    path('accounts/login/', views.login_view),
    
    path('shop/', views.shop_list_view, name='shop_list'),
    path('shop/product/<int:pk>/', views.product_detail_view, name='product_detail'),
    path('shop/product/<int:pk>/buy/', views.purchase_product_view, name='purchase_product'),
    
    path('labs/', views.lab_list_view, name='lab_list'),
    path('labs/create/', views.lab_create_view, name='lab_create'),
    path('labs/<int:pk>/', views.lab_detail_view, name='lab_detail'),
    path('labs/<int:pk>/join/', views.lab_join_view, name='lab_join'),
    
    path('labs/<int:lab_pk>/contribution/add/', views.contribution_create_view, name='contribution_create'),
    path('contribution/<int:pk>/approve/', views.contribution_approve_view, name='contribution_approve'),
    
    path('labs/<int:lab_pk>/oem/request/', views.oem_request_create_view, name='oem_request_create'),
    path('oem/manage/', views.oem_manage_view, name='oem_manage'),
    path('oem/<int:pk>/update/', views.oem_update_view, name='oem_update'),
    path('oem/<int:pk>/pay/', views.oem_pay_view, name='oem_pay'),
    
    path('settlement/', views.settlement_dashboard_view, name='settlement_dashboard'),
    path('demo/switch-role/<str:role_code>/', views.switch_role_view, name='switch_role'),
]
