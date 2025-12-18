from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib import messages
from django.db.models import Q, Count, Sum, Avg
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.utils import timezone
import json
import uuid

from .models import Product, Category, Order, OrderItem, Review, UserProfile, Address, Cart, CartItem


# ==================== ГЛАВНАЯ СТРАНИЦА ====================
def home(request):
    """Главная страница магазина"""
    # Получаем товары для разных секций
    featured_products = Product.objects.filter(in_stock=True).order_by('-created_at')[:8]
    discounted_products = Product.objects.filter(discount_price__isnull=False, in_stock=True)[:6]
    categories = Category.objects.annotate(product_count=Count('products'))

    # Статистика для главной
    stats = {
        'total_products': Product.objects.count(),
        'total_categories': Category.objects.count(),
        'new_products_this_month': Product.objects.filter(
            created_at__month=timezone.now().month
        ).count(),
    }

    context = {
        'featured_products': featured_products,
        'discounted_products': discounted_products,
        'categories': categories,
        'stats': stats,
    }
    return render(request, 'sportshop/index.html', context)


# ==================== КАТАЛОГ ТОВАРОВ ====================
def product_list(request):
    """Страница каталога товаров"""
    products = Product.objects.filter(in_stock=True)
    categories = Category.objects.all()

    # Фильтрация по поисковому запросу
    query = request.GET.get('q')
    if query:
        products = products.filter(
            Q(name__icontains=query) |
            Q(description__icontains=query) |
            Q(category__name__icontains=query)
        )

    # Фильтрация по категории
    category_id = request.GET.get('category')
    if category_id:
        products = products.filter(category_id=category_id)

    # Фильтрация по цене
    min_price = request.GET.get('min_price')
    max_price = request.GET.get('max_price')
    if min_price:
        products = products.filter(price__gte=min_price)
    if max_price:
        products = products.filter(price__lte=max_price)

    # Сортировка
    sort_by = request.GET.get('sort', '-created_at')
    if sort_by == 'name':
        products = products.order_by('name')
    elif sort_by == '-name':
        products = products.order_by('-name')
    elif sort_by == 'price':
        products = products.order_by('price')
    elif sort_by == '-price':
        products = products.order_by('-price')
    else:
        products = products.order_by('-created_at')

    # Пагинация
    paginator = Paginator(products, 12)  # 12 товаров на страницу
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'products': page_obj,
        'categories': categories,
        'total_products': products.count(),
        'sort_by': sort_by,
    }
    return render(request, 'sportshop/catalog.html', context)


# ==================== ДЕТАЛЬНАЯ СТРАНИЦА ТОВАРА ====================
def product_detail(request, product_id):
    """Детальная страница товара"""
    product = get_object_or_404(Product, id=product_id)

    # Похожие товары (той же категории)
    similar_products = Product.objects.filter(
        category=product.category,
        in_stock=True
    ).exclude(id=product_id)[:4]

    # Отзывы к товару
    reviews = Review.objects.filter(product=product).order_by('-created_at')

    # Увеличиваем счетчик просмотров
    product.views += 1
    product.save()

    context = {
        'product': product,
        'similar_products': similar_products,
        'reviews': reviews,
        'reviews_count': reviews.count(),
        'average_rating': reviews.aggregate(avg_rating=Avg('rating'))['avg_rating'] or 0,
    }
    return render(request, 'sportshop/product_detail.html', context)


# ==================== КОРЗИНА ====================
@login_required
def cart_view(request):
    """Просмотр корзины"""
    cart, created = Cart.objects.get_or_create(user=request.user)
    cart_items = cart.items.all()

    # Расчет итогов
    subtotal = sum(item.get_total_price() for item in cart_items)
    delivery_cost = 0  # Базовая стоимость доставки
    grand_total = subtotal + delivery_cost

    context = {
        'cart': cart,
        'cart_items': cart_items,
        'cart_total_quantity': cart.get_total_quantity(),
        'cart_subtotal': subtotal,
        'cart_discount': 0,
        'cart_grand_total': grand_total,
        'delivery_cost': delivery_cost,
    }
    return render(request, 'sportshop/cart.html', context)


@require_POST
@login_required
def add_to_cart(request, product_id):
    """Добавление товара в корзину (AJAX)"""
    product = get_object_or_404(Product, id=product_id)
    cart, created = Cart.objects.get_or_create(user=request.user)

    try:
        data = json.loads(request.body)
        quantity = int(data.get('quantity', 1))
    except:
        quantity = 1

    # Проверяем, есть ли уже товар в корзине
    cart_item, created = CartItem.objects.get_or_create(
        cart=cart,
        product=product,
        defaults={'quantity': quantity}
    )

    if not created:
        cart_item.quantity += quantity
        cart_item.save()

    # Возвращаем JSON для AJAX
    return JsonResponse({
        'success': True,
        'cart_count': cart.get_total_quantity(),
        'item_total': cart_item.get_total_price(),
        'cart_subtotal': cart.get_total_price(),
        'message': f'Товар "{product.name}" добавлен в корзину'
    })


@require_POST
@login_required
def update_cart_item(request, product_id):
    """Обновление количества товара в корзине (AJAX)"""
    product = get_object_or_404(Product, id=product_id)
    cart = get_object_or_404(Cart, user=request.user)

    try:
        data = json.loads(request.body)
        quantity = int(data.get('quantity', 1))
    except:
        return JsonResponse({'success': False, 'error': 'Неверный формат данных'})

    try:
        cart_item = CartItem.objects.get(cart=cart, product=product)
        if quantity <= 0:
            cart_item.delete()
        else:
            cart_item.quantity = quantity
            cart_item.save()
    except CartItem.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Товар не найден в корзине'})

    return JsonResponse({
        'success': True,
        'cart_count': cart.get_total_quantity(),
        'item_total': cart_item.get_total_price() if quantity > 0 else 0,
        'cart_subtotal': cart.get_total_price(),
    })


@require_POST
@login_required
def remove_from_cart(request, product_id):
    """Удаление товара из корзины (AJAX)"""
    product = get_object_or_404(Product, id=product_id)
    cart = get_object_or_404(Cart, user=request.user)

    try:
        cart_item = CartItem.objects.get(cart=cart, product=product)
        cart_item.delete()
    except CartItem.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Товар не найден в корзине'})

    return JsonResponse({
        'success': True,
        'cart_count': cart.get_total_quantity(),
        'cart_subtotal': cart.get_total_price(),
    })


# ==================== ЛИЧНЫЙ КАБИНЕТ ====================
@login_required
def account(request):
    """Главная страница личного кабинета"""
    user = request.user

    # Статистика пользователя
    orders = Order.objects.filter(user=user)
    total_orders = orders.count()
    total_spent = orders.aggregate(total=Sum('total_amount'))['total'] or 0
    active_orders = orders.filter(status__in=['pending', 'processing', 'shipped']).count()

    # Последние заказы
    recent_orders = orders.order_by('-created_at')[:5]

    # Профиль пользователя
    profile, created = UserProfile.objects.get_or_create(user=user)

    context = {
        'user': user,
        'profile': profile,
        'orders_count': total_orders,
        'total_spent': total_spent,
        'active_orders_count': active_orders,
        'recent_orders': recent_orders,
        'bonus_points': profile.bonus_points,
    }
    return render(request, 'sportshop/account.html', context)


@login_required
def account_orders(request):
    """Страница заказов пользователя"""
    orders = Order.objects.filter(user=request.user).order_by('-created_at')

    # Пагинация
    paginator = Paginator(orders, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'orders': page_obj,
        'total_orders': orders.count(),
    }
    return render(request, 'sportshop/account.html', context)


@login_required
def account_profile(request):
    """Редактирование профиля"""
    user = request.user
    profile, created = UserProfile.objects.get_or_create(user=user)

    if request.method == 'POST':
        # Обновление данных пользователя
        user.first_name = request.POST.get('first_name', '')
        user.last_name = request.POST.get('last_name', '')
        user.email = request.POST.get('email', '')
        user.save()

        # Обновление профиля
        profile.phone = request.POST.get('phone', '')
        if request.POST.get('birth_date'):
            profile.birth_date = request.POST.get('birth_date')
        profile.save()

        messages.success(request, 'Профиль успешно обновлен!')
        return redirect('account_profile')

    return render(request, 'sportshop/account.html')


@login_required
def account_addresses(request):
    """Управление адресами доставки"""
    addresses = Address.objects.filter(user=request.user).order_by('-is_default', '-created_at')

    if request.method == 'POST':
        address_id = request.POST.get('address_id')

        if address_id:  # Редактирование существующего адреса
            address = get_object_or_404(Address, id=address_id, user=request.user)
            action = request.POST.get('action')

            if action == 'delete':
                address.delete()
                messages.success(request, 'Адрес удален')
            elif action == 'set_default':
                # Снимаем флаг default со всех адресов
                Address.objects.filter(user=request.user).update(is_default=False)
                address.is_default = True
                address.save()
                messages.success(request, 'Адрес установлен как основной')
            else:
                # Обновление данных адреса
                address.name = request.POST.get('name')
                address.city = request.POST.get('city')
                address.street = request.POST.get('street')
                address.postal_code = request.POST.get('postal_code')
                address.phone = request.POST.get('phone')
                address.is_default = request.POST.get('is_default') == 'on'
                address.save()
                messages.success(request, 'Адрес обновлен')
        else:  # Создание нового адреса
            address = Address.objects.create(
                user=request.user,
                name=request.POST.get('name'),
                city=request.POST.get('city'),
                street=request.POST.get('street'),
                postal_code=request.POST.get('postal_code'),
                phone=request.POST.get('phone'),
                is_default=request.POST.get('is_default') == 'on'
            )

            # Если установлен как основной, снимаем флаг с других
            if address.is_default:
                Address.objects.filter(user=request.user).exclude(id=address.id).update(is_default=False)

            messages.success(request, 'Адрес добавлен')

        return redirect('account_addresses')

    context = {
        'addresses': addresses,
    }
    return render(request, 'sportshop/account.html', context)


@login_required
def account_reviews(request):
    """Отзывы пользователя"""
    reviews = Review.objects.filter(user=request.user).order_by('-created_at')

    if request.method == 'POST':
        review_id = request.POST.get('review_id')
        action = request.POST.get('action')

        if action == 'delete':
            review = get_object_or_404(Review, id=review_id, user=request.user)
            review.delete()
            messages.success(request, 'Отзыв удален')
            return redirect('account_reviews')

    context = {
        'reviews': reviews,
    }
    return render(request, 'sportshop/account.html', context)


# ==================== ОФОРМЛЕНИЕ ЗАКАЗА ====================
@login_required
def checkout(request):
    """Страница оформления заказа"""
    cart = get_object_or_404(Cart, user=request.user)
    cart_items = cart.items.all()

    if not cart_items:
        messages.warning(request, 'Ваша корзина пуста')
        return redirect('cart')

    # Получаем адреса пользователя
    addresses = Address.objects.filter(user=request.user).order_by('-is_default')

    # Расчет стоимости
    subtotal = cart.get_total_price()
    delivery_method = request.GET.get('delivery', 'pickup')

    # Стоимость доставки в зависимости от метода
    delivery_costs = {
        'pickup': 0,
        'courier': 300,
        'post': 250,
        'cdek': 350,
    }
    delivery_cost = delivery_costs.get(delivery_method, 0)
    grand_total = subtotal + delivery_cost

    if request.method == 'POST':
        # Создание заказа
        order = Order.objects.create(
            user=request.user,
            order_number=str(uuid.uuid4())[:8].upper(),
            total_amount=grand_total,
            delivery_method=delivery_method,
            delivery_cost=delivery_cost,
            notes=request.POST.get('notes', ''),
            status='pending'
        )

        # Добавление товаров в заказ
        for cart_item in cart_items:
            OrderItem.objects.create(
                order=order,
                product=cart_item.product,
                quantity=cart_item.quantity,
                price=cart_item.product.get_final_price()
            )

        # Очистка корзины
        cart.items.all().delete()

        messages.success(request, f'Заказ #{order.order_number} успешно оформлен!')
        return redirect('order_detail', order_id=order.id)

    context = {
        'cart': cart,
        'cart_items': cart_items,
        'addresses': addresses,
        'subtotal': subtotal,
        'delivery_cost': delivery_cost,
        'grand_total': grand_total,
        'delivery_method': delivery_method,
    }
    return render(request, 'sportshop/checkout.html', context)


@login_required
def order_detail(request, order_id):
    """Детальная страница заказа"""
    order = get_object_or_404(Order, id=order_id, user=request.user)
    context = {
        'order': order,
        'order_items': order.items.all(),
    }
    return render(request, 'sportshop/order_detail.html', context)


# ==================== АУТЕНТИФИКАЦИЯ ====================
def login_view(request):
    """Страница входа"""
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')

        # Отладочный вывод
        print(f"DEBUG: Получен логин: '{username}', пароль: '{password}'")

        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            messages.success(request, f'Добро пожаловать, {user.username}!')
            return redirect('home')
        else:
            messages.error(request, 'Неверный логин или пароль')

    return render(request, 'sportshop/login.html')


def register_view(request):
    """Страница регистрации"""
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()

            # Создание профиля пользователя
            UserProfile.objects.create(user=user)

            # Автоматический вход после регистрации
            login(request, user)
            messages.success(request, f'Регистрация успешна! Добро пожаловать, {user.username}!')
            return redirect('home')
    else:
        form = UserCreationForm()

    return render(request, 'sportshop/register.html', {'form': form})


@login_required
def logout_view(request):
    """Выход из системы"""
    logout(request)
    messages.success(request, 'Вы успешно вышли из системы')
    return redirect('home')


# ==================== ДОПОЛНИТЕЛЬНЫЕ ФУНКЦИИ ====================
def search(request):
    """Поиск товаров"""
    query = request.GET.get('q', '')

    if query:
        products = Product.objects.filter(
            Q(name__icontains=query) |
            Q(description__icontains=query) |
            Q(category__name__icontains=query)
        )[:50]
    else:
        products = Product.objects.none()

    context = {
        'query': query,
        'products': products,
        'results_count': products.count(),
    }
    return render(request, 'sportshop/search_results.html', context)


@login_required
@require_POST
def add_review(request, product_id):
    """Добавление отзыва к товару (AJAX)"""
    product = get_object_or_404(Product, id=product_id)

    try:
        data = json.loads(request.body)
        rating = int(data.get('rating', 5))
        comment = data.get('comment', '')

        # Проверяем, не оставлял ли пользователь уже отзыв
        existing_review = Review.objects.filter(user=request.user, product=product).first()

        if existing_review:
            # Обновляем существующий отзыв
            existing_review.rating = rating
            existing_review.comment = comment
            existing_review.save()
            message = 'Отзыв обновлен'
        else:
            # Создаем новый отзыв
            Review.objects.create(
                user=request.user,
                product=product,
                rating=rating,
                comment=comment
            )
            message = 'Отзыв добавлен'

        return JsonResponse({
            'success': True,
            'message': message,
            'average_rating': product.get_average_rating(),
            'reviews_count': product.reviews.count(),
        })

    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


def about(request):
    """Страница "О нас" """
    return render(request, 'sportshop/about.html')


def contacts(request):
    """Страница контактов"""
    return render(request, 'sportshop/contacts.html')


def delivery_info(request):
    """Информация о доставке"""
    return render(request, 'sportshop/delivery.html')


def return_policy(request):
    """Условия возврата"""
    return render(request, 'sportshop/returns.html')


# ==================== API ДЛЯ AJAX ====================
@require_POST
@login_required
def apply_coupon(request):
    """Применение промокода (AJAX)"""
    try:
        data = json.loads(request.body)
        coupon_code = data.get('coupon_code', '').strip().upper()

        # Здесь должна быть логика проверки промокода
        # Для примера сделаем тестовый промокод
        valid_coupons = {
            'WELCOME10': 0.10,  # 10% скидка
            'SPORT20': 0.20,  # 20% скидка
            'FREESHIP': 'free_shipping',  # Бесплатная доставка
        }

        cart = get_object_or_404(Cart, user=request.user)
        subtotal = cart.get_total_price()

        if coupon_code in valid_coupons:
            discount_value = valid_coupons[coupon_code]

            if isinstance(discount_value, float):  # Процентная скидка
                discount_amount = subtotal * discount_value
                discount_type = 'percentage'
            else:  # Бесплатная доставка
                discount_amount = 0  # В реальности нужно учитывать стоимость доставки
                discount_type = 'free_shipping'

            # Сохраняем промокод в сессии
            request.session['applied_coupon'] = {
                'code': coupon_code,
                'discount_amount': discount_amount,
                'discount_type': discount_type,
            }

            return JsonResponse({
                'success': True,
                'message': f'Промокод "{coupon_code}" применен!',
                'discount': discount_amount,
                'grand_total': subtotal - discount_amount,
            })
        else:
            return JsonResponse({
                'success': False,
                'message': 'Неверный промокод'
            })

    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Ошибка: {str(e)}'
        })