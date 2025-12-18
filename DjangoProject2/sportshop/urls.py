from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    # ==================== ОСНОВНЫЕ СТРАНИЦЫ ====================
    path('', views.home, name='home'),
    path('catalog/', views.product_list, name='product_list'),
    path('product/<int:product_id>/', views.product_detail, name='product_detail'),
    path('search/', views.search, name='search'),

    # ==================== КОРЗИНА ====================
    path('cart/', views.cart_view, name='cart'),
    path('cart/add/<int:product_id>/', views.add_to_cart, name='add_to_cart'),
    path('cart/update/<int:product_id>/', views.update_cart_item, name='update_cart_item'),
    path('cart/remove/<int:product_id>/', views.remove_from_cart, name='remove_from_cart'),
    path('cart/apply-coupon/', views.apply_coupon, name='apply_coupon'),

    # ==================== ОФОРМЛЕНИЕ ЗАКАЗА ====================
    path('checkout/', views.checkout, name='checkout'),
    path('order/<int:order_id>/', views.order_detail, name='order_detail'),

    # ==================== ЛИЧНЫЙ КАБИНЕТ ====================
    path('account/', views.account, name='account'),
    path('account/orders/', views.account_orders, name='account_orders'),
    path('account/profile/', views.account_profile, name='account_profile'),
    path('account/addresses/', views.account_addresses, name='account_addresses'),
    path('account/reviews/', views.account_reviews, name='account_reviews'),

    # ==================== АУТЕНТИФИКАЦИЯ ====================
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),


    path('logout/', views.logout_view, name='logout'),

    # Стандартные URL для сброса пароля
    path('password-reset/',
         auth_views.PasswordResetView.as_view(
             template_name='sportshop/password_reset.html',
             email_template_name='sportshop/password_reset_email.html',
             subject_template_name='sportshop/password_reset_subject.txt'
         ),
         name='password_reset'),

    path('password-reset/done/',
         auth_views.PasswordResetDoneView.as_view(
             template_name='sportshop/password_reset_done.html'
         ),
         name='password_reset_done'),

    path('password-reset-confirm/<uidb64>/<token>/',
         auth_views.PasswordResetConfirmView.as_view(
             template_name='sportshop/password_reset_confirm.html'
         ),
         name='password_reset_confirm'),

    path('password-reset-complete/',
         auth_views.PasswordResetCompleteView.as_view(
             template_name='sportshop/password_reset_complete.html'
         ),
         name='password_reset_complete'),

    path('password-change/',
         auth_views.PasswordChangeView.as_view(
             template_name='sportshop/password_change.html'
         ),
         name='password_change'),

    path('password-change/done/',
         auth_views.PasswordChangeDoneView.as_view(
             template_name='sportshop/password_change_done.html'
         ),
         name='password_change_done'),

    # ==================== ИНФОРМАЦИОННЫЕ СТРАНИЦЫ ====================
    path('about/', views.about, name='about'),
    path('contacts/', views.contacts, name='contacts'),
    path('delivery/', views.delivery_info, name='delivery'),
    path('returns/', views.return_policy, name='returns'),

    # ==================== API ДЛЯ AJAX ====================
    path('api/review/<int:product_id>/', views.add_review, name='add_review'),

    # ==================== АДМИН-ПАНЕЛЬ (упрощенная) ====================

]