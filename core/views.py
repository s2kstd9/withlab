from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Sum, Q
from django.http import JsonResponse, HttpResponseRedirect
from django.urls import reverse

from .models import User, Category, Product, Lab, LabMember, OemRequest, Contribution, EquityHistory, Order, OrderItem, ProfitSettlement, ProfitPayout
from .forms import LabForm, OemRequestForm, ContributionForm, EquityApprovalForm, SignUpForm, LoginForm, UserProfileForm
from .services import EquityEngineService, ProfitSettlementEngineService

def home_view(request):
    """
    메인 홈 View (Professional Clean & Simple)
    - 대학 연구소 R&D 소셜 레시피
    - 공개 오픈 R&D Virtual Lab
    - 추천 완제품 & DIY 원료 키트
    """
    public_labs = Lab.objects.filter(is_public=True).order_by('-created_at')[:3]
    products = Product.objects.filter(is_active=True).order_by('-created_at')[:6]
    stats = {
        'total_labs': Lab.objects.filter(is_public=True).count(),
        'total_products': Product.objects.filter(is_active=True).count(),
        'total_contributions': Contribution.objects.filter(is_approved=True).count(),
    }
    return render(request, 'home.html', {
        'labs': public_labs,
        'products': products,
        'stats': stats,
    })


def shop_list_view(request):
    """
    쇼핑몰 & DIY 원료 상점 View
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
    상품 상세 View (공개 레시피 및 기대 효과)
    """
    product = get_object_or_404(Product, pk=pk)
    related_products = Product.objects.filter(category=product.category).exclude(pk=product.pk)[:3]

    return render(request, 'shop/detail.html', {
        'product': product,
        'related_products': related_products,
    })


def lab_list_view(request):
    """
    오픈 R&D Virtual Lab 목록 View (공개 연구방만 표시)
    """
    status_filter = request.GET.get('status')
    labs = Lab.objects.filter(is_public=True).order_by('-created_at')

    if status_filter:
        labs = labs.filter(status=status_filter)

    return render(request, 'labs/list.html', {
        'labs': labs,
        'selected_status': status_filter,
    })


def lab_detail_view(request, pk):
    """
    Virtual Lab 상세 View (개방/비개방 권한 관리 적용)
    """
    lab = get_object_or_404(Lab, pk=pk)
    
    # 비공개 연구방인 경우 주인/멤버/관리자만 접근 허용
    is_member = request.user.is_authenticated and (lab.owner == request.user or lab.members.filter(user=request.user, status='APPROVED').exists() or request.user.is_admin_role())
    if not lab.is_public and not is_member:
        messages.error(request, "해당 연구방은 비공개(Private) 상태입니다. 소속 연구원 및 팀장만 접근할 수 있습니다.")
        return redirect('lab_list')

    approved_members = lab.members.filter(status='APPROVED')
    pending_members = lab.members.filter(status='PENDING')
    
    contributions = lab.contributions.all().order_by('-created_at')
    approved_contributions = lab.contributions.filter(is_approved=True)
    equity_histories = lab.equity_histories.all()
    oem_requests = lab.oem_requests.all().order_by('-created_at')
    
    # 사용자별 지분 합계
    user_equity_summary = {}
    for c in approved_contributions:
        user_equity_summary[c.researcher] = user_equity_summary.get(c.researcher, Decimal('0.0')) + c.equity_share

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
    """
    if request.method == 'POST':
        form = LabForm(request.POST)
        if form.is_valid():
            lab = form.save(commit=False)
            lab.owner = request.user
            lab.save()

            if request.user.role == 'MEMBER':
                request.user.role = 'LEADER'
                request.user.save()

            messages.success(request, f"'{lab.title}' 연구방이 성공적으로 개설되었습니다. (연구팀장 권한 부여)")
            return redirect('lab_detail', pk=lab.pk)
    else:
        form = LabForm()

    return render(request, 'labs/create.html', {'form': form})


@login_required
def lab_toggle_public_view(request, pk):
    """
    연구방 개방/비개방 (공개/비공개) 상태 전환 View (Lab Owner 전용)
    """
    lab = get_object_or_404(Lab, pk=pk)
    if request.user != lab.owner and not request.user.is_admin_role():
        messages.error(request, "연구팀장만 연구방 공개 여부를 변경할 수 있습니다.")
        return redirect('lab_detail', pk=pk)

    lab.is_public = not lab.is_public
    lab.save()

    status_str = "공개(Public)" if lab.is_public else "비공개(Private)"
    messages.success(request, f"연구방이 '{status_str}' 상태로 변경되었습니다.")
    return redirect('lab_detail', pk=pk)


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
        messages.info(request, f"이미 신청 처리 상태입니다: {existing.get_status_display()}")
        return redirect('lab_detail', pk=pk)

    message_text = request.POST.get('message', '연구원으로 참여하여 아이디어 및 개발에 기여하고 싶습니다.')
    LabMember.objects.create(lab=lab, user=request.user, message=message_text, status='APPROVED')
    
    if request.user.role == 'MEMBER':
        request.user.role = 'RESEARCHER'
        request.user.save()

    messages.success(request, f"'{lab.title}' 연구방에 연구원으로 합류하였습니다.")
    return redirect('lab_detail', pk=pk)


@login_required
def lab_member_manage_view(request, member_pk, action):
    """
    연구팀장의 연구원 참여 신청 승인/거절 관리
    """
    member = get_object_or_404(LabMember, pk=member_pk)
    lab = member.lab

    if request.user != lab.owner and not request.user.is_admin_role():
        messages.error(request, "연구팀장만 멤버 신청을 관리할 수 있습니다.")
        return redirect('lab_detail', pk=lab.pk)

    if action == 'approve':
        member.status = 'APPROVED'
        member.save()
        if member.user.role == 'MEMBER':
            member.user.role = 'RESEARCHER'
            member.user.save()
        messages.success(request, f"'{member.user.username}' 님의 연구원 승인이 완료되었습니다.")
    elif action == 'reject':
        member.status = 'REJECTED'
        member.save()
        messages.info(request, f"'{member.user.username}' 님의 신청이 거절되었습니다.")

    return redirect('lab_detail', pk=lab.pk)


@login_required
def contribution_create_view(request, lab_pk):
    """
    연구실적 인정 요청 제출 View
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
    연구팀장(Lab Owner)의 연구실적 검토 & 지분 부여 (Audit Log 기록)
    """
    contribution = get_object_or_404(Contribution, pk=pk)
    lab = contribution.lab

    if request.user != lab.owner and not request.user.is_admin_role():
        messages.error(request, "연구팀장만 지분을 승인할 수 있습니다.")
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
    연구팀장이 대학 연구실에 위탁제조(OEM/ODM) 신청 View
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

            messages.success(request, "대학 연구실에 위탁제조(OEM/ODM) 신청이 완료되었습니다. 산학 연구실 검토 후 안내됩니다.")
            return redirect('lab_detail', pk=lab_pk)
    else:
        form = OemRequestForm()

    return render(request, 'oem/request_form.html', {'form': form, 'lab': lab})


@login_required
def purchase_product_view(request, pk):
    """
    상품 구매 및 내부 이익 정산 자동 실행 View
    - 정산 수식 및 엔진은 외부에 노출하지 않고 내부 처리
    """
    product = get_object_or_404(Product, pk=pk)
    quantity = int(request.POST.get('quantity', 1))

    total_amount = product.price * quantity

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

    # 내부 이익 정산 엔진 실행 (비공개 연산)
    if product.lab:
        ProfitSettlementEngineService.process_order_settlement(order)
        messages.success(request, f"'{product.name}' {quantity}개 구매가 완결되었습니다. 해당 제품 R&D 연구원에게 수익이 내부 정산되었습니다.")
    else:
        messages.success(request, f"'{product.name}' {quantity}개 구매가 완료되었습니다.")

    return redirect('profile')


# 회원가입, 로그인, 로그아웃, 마이페이지, 회원 탈퇴 View
def signup_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username']
            if User.objects.filter(username=username).exists():
                messages.error(request, f"이미 존재해 사용하는 아이디입니다: {username}")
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
                messages.success(request, f"{user.username}님, 환영합니다.")
                return redirect(next_url)
            else:
                messages.error(request, "아이디 또는 비밀번호가 일치하지 않습니다.")
    else:
        form = LoginForm()

    return render(request, 'login.html', {
        'form': form,
        'next_url': next_url,
    })


def logout_view(request):
    logout(request)
    messages.info(request, "로그아웃되었습니다.")
    return redirect('home')


@login_required
def profile_view(request):
    """
    마이페이지 View (내 정보, 내 가입/개설 연구방, 내 지분 현황, 내 수익 정산금/마일리지 내역)
    """
    user = request.user
    my_labs = Lab.objects.filter(owner=user)
    joined_labs = LabMember.objects.filter(user=user, status='APPROVED')
    my_contributions = Contribution.objects.filter(researcher=user)
    my_equity_histories = EquityHistory.objects.filter(user=user)
    my_payouts = ProfitPayout.objects.filter(user=user).order_by('-created_at')

    if request.method == 'POST':
        form = UserProfileForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, "회원 정보가 저장되었습니다.")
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
    })


@login_required
def delete_account_view(request):
    """
    회원 탈퇴 View
    """
    if request.method == 'POST':
        user = request.user
        logout(request)
        user.delete()
        messages.success(request, "회원 탈퇴 처리가 완료되었습니다. 이용해 주셔서 감사합니다.")
        return redirect('home')

    return render(request, 'delete_account.html')
