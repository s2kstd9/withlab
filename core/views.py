from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Sum, Q, Count
from django.http import JsonResponse, HttpResponseRedirect
from django.urls import reverse

from .models import User, Category, Product, Lab, LabMember, OemRequest, Contribution, EquityHistory, Order, OrderItem, ProfitSettlement, ProfitPayout
from .forms import LabForm, OemRequestForm, OemQuoteForm, ContributionForm, EquityApprovalForm, SignUpForm, LoginForm, UserProfileForm
from .services import EquityEngineService, ProfitSettlementEngineService

def home_view(request):
    """
    플랫폼 메인 홈 View
    - 대학 연구소 R&D 공유
    - 인기 오픈 R&D Virtual Lab
    - 추천 DIY 원료 & 완성품 화장품
    """
    labs = Lab.objects.all().order_by('-created_at')[:4]
    products = Product.objects.filter(is_active=True).order_by('-created_at')[:6]
    stats = {
        'total_labs': Lab.objects.count(),
        'total_products': Product.objects.count(),
        'total_contributions': Contribution.objects.filter(is_approved=True).count(),
        'total_settlements': ProfitPayout.objects.aggregate(total=Sum('payout_amount'))['total'] or 0,
    }
    return render(request, 'home.html', {
        'labs': labs,
        'products': products,
        'stats': stats,
    })


def shop_list_view(request):
    """
    쇼핑몰 & DIY 원료 상점
    - 카테고리 필터 (완성품, 원료, DIY 키트)
    """
    category_slug = request.GET.get('category')
    search_query = request.GET.get('q', '')

    products = Product.objects.filter(is_active=True)

    if category_slug:
        products = products.filter(category__slug=category_slug)
    if search_query:
        products = products.filter(Q(name__icontains=search_query) | Q(expected_effect__icontains=search_query))

    categories = Category.objects.all()

    return render(request, 'shop/index.html', {
        'products': products,
        'categories': categories,
        'selected_category': category_slug,
        'search_query': search_query,
    })


def product_detail_view(request, pk):
    """
    상품 상세페이지 (공개 레시피, 기대효과, 정산 구조 시각화)
    """
    product = get_object_or_404(Product, pk=pk)
    related_products = Product.objects.filter(category=product.category).exclude(pk=product.pk)[:3]
    unit_net_profit = product.calculate_unit_net_profit()

    return render(request, 'shop/detail.html', {
        'product': product,
        'related_products': related_products,
        'unit_net_profit': unit_net_profit,
    })


def lab_list_view(request):
    """
    오픈 R&D Virtual Lab 목록 View
    """
    status_filter = request.GET.get('status')
    labs = Lab.objects.all().order_by('-created_at')

    if status_filter:
        labs = labs.filter(status=status_filter)

    return render(request, 'labs/list.html', {
        'labs': labs,
        'selected_status': status_filter,
    })


def lab_detail_view(request, pk):
    """
    개인 연구방(Virtual Lab) 상세 View
    - 스토리 & 상세 레시피
    - OEM/ODM 제조 의뢰 현황
    - 연구팀 및 참여 신청
    - 연구 실적 목록 & 지분 배분율
    - 무결성 이력 (Equity History Audit Log)
    """
    lab = get_object_or_404(Lab, pk=pk)
    approved_members = lab.members.filter(status='APPROVED')
    pending_members = lab.members.filter(status='PENDING')
    
    # 지분 현황 및 실적
    contributions = lab.contributions.all().order_by('-created_at')
    approved_contributions = lab.contributions.filter(is_approved=True)
    equity_histories = lab.equity_histories.all()
    oem_requests = lab.oem_requests.all().order_by('-created_at')
    
    # 지분 분포 요약 (사용자별 지분율)
    user_equity_summary = {}
    for c in approved_contributions:
        user_equity_summary[c.researcher] = user_equity_summary.get(c.researcher, Decimal('0.0')) + c.equity_share

    # 현재 로그인 유저의 멤버십 상태
    user_member_status = None
    if request.user.is_authenticated:
        m = lab.members.filter(user=request.user).first()
        if m:
            user_member_status = m.status

    equity_form = EquityApprovalForm()

    return render(request, 'labs/detail.html', {
        'lab': lab,
        'approved_members': approved_members,
        'pending_members': pending_members,
        'contributions': contributions,
        'equity_histories': equity_histories,
        'oem_requests': oem_requests,
        'user_equity_summary': user_equity_summary,
        'total_assigned_equity': lab.get_total_assigned_equity(),
        'remaining_equity': lab.get_remaining_equity(),
        'user_member_status': user_member_status,
        'equity_form': equity_form,
    })


@login_required
def lab_create_view(request):
    """
    신규 Virtual Lab 개설 View
    - 개설 신청 시 유저 롤이 LEADER로 활성화
    """
    if request.method == 'POST':
        form = LabForm(request.POST)
        if form.is_valid():
            lab = form.save(commit=False)
            lab.owner = request.user
            lab.save()

            # 유저 권한 LEADER 승급
            if request.user.role == 'MEMBER':
                request.user.role = 'LEADER'
                request.user.save()

            messages.success(request, f"'{lab.title}' 연구방이 성공적으로 개설되었습니다! (연구팀장 권한 부여)")
            return redirect('lab_detail', pk=lab.pk)
    else:
        form = LabForm()

    return render(request, 'labs/create.html', {'form': form})


@login_required
def lab_join_view(request, pk):
    """
    연구방에 연구원으로 참여 신청
    """
    lab = get_object_or_404(Lab, pk=pk)
    if lab.owner == request.user:
        messages.warning(request, "자신의 연구방에는 참여 신청할 수 없습니다.")
        return redirect('lab_detail', pk=pk)

    existing = LabMember.objects.filter(lab=lab, user=request.user).first()
    if existing:
        messages.info(request, f"이미 신청 상태입니다: {existing.get_status_display()}")
        return redirect('lab_detail', pk=pk)

    message_text = request.POST.get('message', '연구원으로 참여하여 아이디어 및 개발에 기여하고 싶습니다.')
    LabMember.objects.create(lab=lab, user=request.user, message=message_text, status='APPROVED') # 데모 편의상 자동 승인 처리
    
    # 롤이 MEMBER라면 RESEARCHER로 승급
    if request.user.role == 'MEMBER':
        request.user.role = 'RESEARCHER'
        request.user.save()

    messages.success(request, f"'{lab.title}' 연구방에 연구원으로 합류하였습니다.")
    return redirect('lab_detail', pk=pk)


@login_required
def contribution_create_view(request, lab_pk):
    """
    연구실적 인정 요청 제출
    """
    lab = get_object_or_404(Lab, pk=lab_pk)
    if request.method == 'POST':
        form = ContributionForm(request.POST)
        if form.is_valid():
            contribution = form.save(commit=False)
            contribution.lab = lab
            contribution.researcher = request.user
            contribution.save()
            messages.success(request, "연구실적 인정 요청이 제출되었습니다. 연구팀장의 검토 및 지분 승인을 기다립니다.")
            return redirect('lab_detail', pk=lab_pk)
    else:
        form = ContributionForm()

    return render(request, 'labs/contribution_form.html', {'form': form, 'lab': lab})


@login_required
def contribution_approve_view(request, pk):
    """
    연구팀장(Lab Owner)의 연구실적 검토 & 지분 부여
    - EquityEngineService 호출로 검토 및 Append-Only Audit Log 기록
    """
    contribution = get_object_or_404(Contribution, pk=pk)
    lab = contribution.lab

    if request.user != lab.owner and not request.user.is_admin_role():
        messages.error(request, "연구팀장 또는 전체 관리자만 지분을 승인할 수 있습니다.")
        return redirect('lab_detail', pk=lab.pk)

    if request.method == 'POST':
        form = EquityApprovalForm(request.POST)
        if form.is_valid():
            granted_equity = form.cleaned_data['equity_share']
            reason = form.cleaned_data['reason']
            try:
                EquityEngineService.approve_contribution(contribution, granted_equity, reason)
                messages.success(request, f"'{contribution.researcher.username}' 연구원에게 지분 {granted_equity}%가 정상 부여되고 무결성 이력에 기록되었습니다.")
            except Exception as e:
                messages.error(request, str(e))

    return redirect('lab_detail', pk=lab.pk)


@login_required
def oem_request_create_view(request, lab_pk):
    """
    연구팀장이 대학 연구실에 위탁제조(OEM/ODM) 신청
    """
    lab = get_object_or_404(Lab, pk=lab_pk)
    if request.user != lab.owner and not request.user.is_admin_role():
        messages.error(request, "연구팀장만 위탁제조를 의뢰할 수 있습니다.")
        return redirect('lab_detail', pk=lab_pk)

    if request.method == 'POST':
        form = OemRequestForm(request.POST)
        if form.is_valid():
            oem = form.save(commit=False)
            oem.lab = lab
            oem.requester = request.user
            oem.status = 'PENDING'
            oem.save()

            lab.status = 'OEM_REQUESTED'
            lab.save()

            messages.success(request, "대학 연구실에 위탁제조(OEM/ODM) 신청이 완료되었습니다. 견적 검토 후 수일 내 안내됩니다.")
            return redirect('lab_detail', pk=lab_pk)
    else:
        form = OemRequestForm()

    return render(request, 'oem/request_form.html', {'form': form, 'lab': lab})


@login_required
def oem_manage_view(request):
    """
    전체 관리자 (대학 연구소)의 위탁 제조 요청 승인/견적 발송 및 상태 관리 View
    """
    if not request.user.is_admin_role() and request.user.role != 'LEADER':
        messages.error(request, "접근 권한이 없습니다.")
        return redirect('home')

    oem_requests = OemRequest.objects.all().order_by('-created_at')

    return render(request, 'oem/manage.html', {
        'oem_requests': oem_requests
    })


@login_required
def oem_update_view(request, pk):
    """
    대학 연구소: 견적 발행 및 승인/제조 진행 상태 변경
    """
    oem = get_object_or_404(OemRequest, pk=pk)
    if not request.user.is_admin_role():
        messages.error(request, "대학 연구실(전체 관리자) 권한이 필요합니다.")
        return redirect('oem_manage')

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'issue_quote':
            oem.estimated_material_cost = Decimal(request.POST.get('material_cost', '0'))
            oem.estimated_production_cost = Decimal(request.POST.get('production_cost', '0'))
            oem.estimated_delivery = request.POST.get('delivery', '승인 후 14일')
            oem.admin_notes = request.POST.get('notes', '제조 레시피 검토 완료. 승인되었습니다.')
            oem.status = 'QUOTED'
            oem.save()
            oem.lab.status = 'OEM_APPROVED'
            oem.lab.save()
            messages.success(request, f"OEM #{oem.id} 견적이 발행되었습니다.")
        elif action == 'start_production':
            oem.status = 'IN_PRODUCTION'
            oem.save()
            oem.lab.status = 'IN_PRODUCTION'
            oem.lab.save()
            messages.success(request, f"OEM #{oem.id} 생산이 시작되었습니다.")
        elif action == 'deliver_and_launch':
            oem.status = 'DELIVERED'
            oem.save()
            oem.lab.status = 'COMMERCIALIZED'
            oem.lab.save()

            # 완제품 상품 자동 생성 등록
            cat = Category.objects.filter(slug='finished').first() or Category.objects.first()
            prod, created = Product.objects.get_or_create(
                lab=oem.lab,
                defaults={
                    'category': cat,
                    'product_type': 'FINISHED',
                    'name': f"[연구소 직영] {oem.lab.title}",
                    'subtitle': oem.lab.target_effect,
                    'price': Decimal('38000'),
                    'cost_price': Decimal('8000'),
                    'oem_cost_per_unit': (oem.total_estimated_cost() / oem.batch_quantity) if oem.batch_quantity else Decimal('5000'),
                    'platform_fee_rate': Decimal('10.0'),
                    'stock': oem.batch_quantity,
                    'image_url': oem.lab.image_url or 'https://images.unsplash.com/photo-1556228720-195a672e8a03?auto=format&fit=crop&w=600&q=80',
                    'recipe_details': oem.lab.recipe_info,
                    'expected_effect': oem.lab.description,
                }
            )
            messages.success(request, f"시제품 납품 완료 및 상점 내 완제품 화장품('{prod.name}')으로 정식 출시되었습니다!")

    return redirect('oem_manage')


@login_required
def oem_pay_view(request, pk):
    """
    연구팀장의 견적 결제 승인
    """
    oem = get_object_or_404(OemRequest, pk=pk)
    if request.user != oem.requester and not request.user.is_admin_role():
        messages.error(request, "권한이 없습니다.")
        return redirect('lab_detail', pk=oem.lab.pk)

    oem.status = 'PAYMENT_DONE'
    oem.save()
    oem.lab.status = 'IN_PRODUCTION'
    oem.lab.save()

    messages.success(request, "견적 결제가 완료되었습니다. 대학 연구실에서 생산에 착수합니다.")
    return redirect('lab_detail', pk=oem.lab.pk)


@login_required
def settlement_dashboard_view(request):
    """
    이익 정산 엔진 (Profit Distribution Engine) 대시보드
    - 플랫폼 총 매출액, 원가, 위탁제조비, 수수료, 순이익 및 지분별 자동 배분 내역
    """
    settlements = ProfitSettlement.objects.all().order_by('-created_at')
    payouts = ProfitPayout.objects.all().order_by('-created_at')

    # 사용자 본인의 총 수령 정산금
    my_payouts = ProfitPayout.objects.filter(user=request.user)
    my_total_earned = my_payouts.aggregate(total=Sum('payout_amount'))['total'] or 0

    # 종합 통계
    total_stats = {
        'total_revenue': ProfitSettlement.objects.aggregate(total=Sum('total_revenue'))['total'] or 0,
        'total_net_profit': ProfitSettlement.objects.aggregate(total=Sum('net_profit'))['total'] or 0,
        'total_payouts': ProfitPayout.objects.aggregate(total=Sum('payout_amount'))['total'] or 0,
    }

    return render(request, 'settlement/dashboard.html', {
        'settlements': settlements,
        'payouts': payouts,
        'my_payouts': my_payouts,
        'my_total_earned': my_total_earned,
        'total_stats': total_stats,
    })


@login_required
def purchase_product_view(request, pk):
    """
    상품 즉시 구매 및 자동 이익 정산 트러거 시뮬레이터 View
    """
    product = get_object_or_404(Product, pk=pk)
    quantity = int(request.POST.get('quantity', 1))

    total_amount = product.price * quantity

    # 1. 주문 생성
    order = Order.objects.create(
        user=request.user,
        total_amount=total_amount,
        status='COMPLETED'
    )
    OrderItem.objects.create(
        order=order,
        product=product,
        quantity=quantity,
        unit_price=product.price
    )

    # 2. 이익 정산 엔진 가동
    if product.lab:
        ProfitSettlementEngineService.process_order_settlement(order)
        messages.success(request, f"'{product.name}' {quantity}개 구매가 완료되었습니다! 이익 정산 엔진이 가동되어 해당 연구방 지분권자에게 순이익이 자동 분배되었습니다.")
    else:
        messages.success(request, f"'{product.name}' {quantity}개 구매가 완료되었습니다.")

    return redirect('settlement_dashboard')


def signup_view(request):
    """
    신규 회원가입 View
    """
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username']
            if User.objects.filter(username=username).exists():
                messages.error(request, f"이미 존재하는 아이디입니다: {username}")
            else:
                user = User.objects.create_user(
                    username=username,
                    email=form.cleaned_data['email'],
                    password=form.cleaned_data['password'],
                    role=form.cleaned_data['role'],
                    bio=form.cleaned_data.get('bio', ''),
                    bank_account=form.cleaned_data.get('bank_account', ''),
                )
                login(request, user)
                messages.success(request, f"환영합니다, {user.username}님! [{user.get_role_display()}] 권한으로 회원가입이 완료되었습니다.")
                return redirect('home')
    else:
        form = SignUpForm()

    return render(request, 'signup.html', {'form': form})


def login_view(request):
    """
    로그인 View (일반 ID/PW 로그인 + 1-Click 시연 데모 로그인 지원)
    """
    next_url = request.GET.get('next', '/')
    if request.user.is_authenticated:
        return redirect(next_url)

    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            user = authenticate(request, username=username, password=password)
            if user is not None:
                login(request, user)
                messages.success(request, f"{user.username}님, 로그인되었습니다.")
                return redirect(next_url)
            else:
                messages.error(request, "아이디 또는 비밀번호가 올바르지 않습니다.")
    else:
        form = LoginForm()

    demo_users_list = [
        ('ADMIN', '👑 전체관리자 (대학 연구소)', User.objects.filter(role='ADMIN').first()),
        ('LEADER', '🧪 연구팀장 (Lab Owner)', User.objects.filter(role='LEADER').first()),
        ('RESEARCHER', '🔬 연구원 (Researcher)', User.objects.filter(role='RESEARCHER').first()),
        ('MEMBER', '🛍️ 일반회원 (Member)', User.objects.filter(role='MEMBER').first()),
    ]
    return render(request, 'login.html', {
        'form': form,
        'next_url': next_url,
        'demo_users_list': demo_users_list,
    })


def logout_view(request):
    """
    로그아웃 View
    """
    logout(request)
    messages.info(request, "로그아웃되었습니다.")
    return redirect('home')


@login_required
def profile_view(request):
    """
    마이페이지 View (내 정보, 내 지분 현황, 내가 가입한 연구방, 내 실적 및 정산 내역)
    """
    user = request.user
    my_labs = Lab.objects.filter(owner=user)
    joined_labs = LabMember.objects.filter(user=user, status='APPROVED')
    my_contributions = Contribution.objects.filter(researcher=user)
    my_equity_histories = EquityHistory.objects.filter(user=user)
    my_payouts = ProfitPayout.objects.filter(user=user)
    my_total_payout = my_payouts.aggregate(total=Sum('payout_amount'))['total'] or 0

    if request.method == 'POST':
        form = UserProfileForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, "회원 정보가 성공적으로 수정되었습니다.")
            return redirect('profile')
    else:
        form = UserProfileForm(instance=user)

    return render(request, 'profile.html', {
        'form': form,
        'my_labs': my_labs,
        'joined_labs': joined_labs,
        'my_contributions': my_contributions,
        'my_equity_histories': my_equity_histories,
        'my_payouts': my_payouts,
        'my_total_payout': my_total_payout,
    })


def switch_role_view(request, role_code):
    """
    데모용 빠른 역할 스위처 View
    """
    target_user = User.objects.filter(role=role_code).first()
    next_url = request.GET.get('next') or request.META.get('HTTP_REFERER') or '/'

    if target_user:
        login(request, target_user)
        messages.info(request, f"사용자 계정이 [{target_user.get_role_display()}] ({target_user.username})로 스위칭되었습니다.")
    else:
        messages.error(request, f"해당 역할({role_code})의 사용자 계정을 찾을 수 없습니다.")

    return redirect(next_url)


