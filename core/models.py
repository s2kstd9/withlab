from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db.models import Sum

# 1. 사용자 모델 (User Roles)
class User(AbstractUser):
    ROLE_CHOICES = (
        ('ADMIN', '전체 관리자 (대학 연구소)'),
        ('LEADER', '연구팀장 (Lab Owner)'),
        ('RESEARCHER', '연구원 (Researcher)'),
        ('MEMBER', '일반 회원 (Member)'),
    )
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='MEMBER')
    bio = models.TextField(blank=True, default='')
    bank_account = models.CharField(max_length=100, blank=True, default='', verbose_name='정산 계좌 정보')
    avatar_url = models.CharField(max_length=255, blank=True, default='')

    def is_admin_role(self):
        return self.role == 'ADMIN' or self.is_superuser

    def is_leader_role(self):
        return self.role == 'LEADER' or self.is_admin_role()

    def is_researcher_role(self):
        return self.role in ['LEADER', 'RESEARCHER', 'ADMIN']

    def __str__(self):
        return f"{self.username} [{self.get_role_display()}]"


# 2. 카테고리 모델
class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    description = models.TextField(blank=True, default='')

    class Meta:
        verbose_name_plural = 'Categories'

    def __str__(self):
        return self.name


# 3. 연구방 모델 (Virtual Lab)
class Lab(models.Model):
    STATUS_CHOICES = (
        ('PLANNING', '연구 아이디어 제안'),
        ('OEM_REQUESTED', '위탁제조 검토중'),
        ('OEM_APPROVED', '위탁제조 승인완료'),
        ('IN_PRODUCTION', '시제품/소량 생산중'),
        ('TESTING', '테스트 & 효능 검증'),
        ('COMMERCIALIZED', '완제품 판매중'),
    )
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='my_labs')
    title = models.CharField(max_length=200, verbose_name='연구방 제목')
    description = models.TextField(verbose_name='개발 스토리 및 기대효과')
    recipe_info = models.TextField(verbose_name='상세 제작 레시피')
    target_effect = models.CharField(max_length=150, blank=True, default='피부 장벽 강화 및 수분 공급')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PLANNING')
    image_url = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def get_total_assigned_equity(self):
        result = Contribution.objects.filter(lab=self, is_approved=True).aggregate(total=Sum('equity_share'))['total']
        return result or 0.0

    def get_remaining_equity(self):
        return max(0.0, 100.0 - float(self.get_total_assigned_equity()))

    def __str__(self):
        return f"[{self.get_status_display()}] {self.title} (팀장: {self.owner.username})"


# 4. 연구방 연구원 참여 모델
class LabMember(models.Model):
    STATUS_CHOICES = (
        ('PENDING', '승인 대기'),
        ('APPROVED', '참여 승인'),
        ('REJECTED', '거절됨'),
    )
    lab = models.ForeignKey(Lab, on_delete=models.CASCADE, related_name='members')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='joined_labs')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PENDING')
    message = models.TextField(blank=True, default='', verbose_name='참여 신청 한마디')
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('lab', 'user')

    def __str__(self):
        return f"{self.user.username} -> {self.lab.title} ({self.get_status_display()})"


# 5. 상품 모델 (완성품, 원료, DIY 키트)
class Product(models.Model):
    TYPE_CHOICES = (
        ('FINISHED', '완성품 화장품'),
        ('RAW_MATERIAL', '화장품 원료'),
        ('DIY_KIT', 'DIY 연구 키트'),
    )
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products')
    lab = models.ForeignKey(Lab, on_delete=models.SET_NULL, null=True, blank=True, related_name='products')
    product_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='FINISHED')
    name = models.CharField(max_length=200)
    subtitle = models.CharField(max_length=255, blank=True, default='')
    price = models.DecimalField(max_digits=10, decimal_places=0, verbose_name='판매가 (원)')
    cost_price = models.DecimalField(max_digits=10, decimal_places=0, default=0, verbose_name='원가 (원)')
    oem_cost_per_unit = models.DecimalField(max_digits=10, decimal_places=0, default=0, verbose_name='단당 위탁제조비 (원)')
    platform_fee_rate = models.DecimalField(max_digits=5, decimal_places=2, default=10.0, verbose_name='플랫폼 수수료율 (%)')
    stock = models.IntegerField(default=100)
    image_url = models.CharField(max_length=255, blank=True, default='')
    recipe_details = models.TextField(blank=True, default='', verbose_name='공개 레시피')
    expected_effect = models.TextField(blank=True, default='', verbose_name='기대 효과')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def calculate_unit_net_profit(self):
        fee = self.price * (self.platform_fee_rate / 100)
        return self.price - (self.cost_price + self.oem_cost_per_unit + fee)

    def __str__(self):
        return f"[{self.get_product_type_display()}] {self.name} - {int(self.price):,}원"


# 6. OEM/ODM 제조 요청 모델 (대학 연구소 위탁)
class OemRequest(models.Model):
    STATUS_CHOICES = (
        ('PENDING', '제조 검토 요청'),
        ('QUOTED', '견적 발행 완료'),
        ('PAYMENT_DONE', '제작 결제 완료'),
        ('IN_PRODUCTION', '대학 연구실 제조중'),
        ('DELIVERED', '시제품/완제품 전달완료'),
        ('REJECTED', '요청 거절'),
    )
    lab = models.ForeignKey(Lab, on_delete=models.CASCADE, related_name='oem_requests')
    requester = models.ForeignKey(User, on_delete=models.CASCADE, related_name='oem_requests')
    batch_quantity = models.IntegerField(default=100, verbose_name='의뢰 수량 (개)')
    request_notes = models.TextField(verbose_name='의뢰 사양 및 특이사항')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    estimated_material_cost = models.DecimalField(max_digits=10, decimal_places=0, default=0, verbose_name='견적: 재료비 (원)')
    estimated_production_cost = models.DecimalField(max_digits=10, decimal_places=0, default=0, verbose_name='견적: 제작비 (원)')
    estimated_delivery = models.CharField(max_length=100, blank=True, default='승인 후 약 14일 소요', verbose_name='납품 예정일')
    admin_notes = models.TextField(blank=True, default='', verbose_name='대학 연구실 검토 의견')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def total_estimated_cost(self):
        return self.estimated_material_cost + self.estimated_production_cost

    def __str__(self):
        return f"OEM #{self.id} - {self.lab.title} ({self.get_status_display()})"


# 7. 연구실적 및 지분 모델 (Contribution & Equity)
class Contribution(models.Model):
    TYPE_CHOICES = (
        ('IDEA', '아이디어 제안'),
        ('EXPERIMENT', '실험 & 포뮬레이션'),
        ('PROMOTION', '홍보 & 리뷰'),
        ('ETC', '기타 활동'),
    )
    lab = models.ForeignKey(Lab, on_delete=models.CASCADE, related_name='contributions')
    researcher = models.ForeignKey(User, on_delete=models.CASCADE, related_name='contributions')
    type = models.CharField(max_length=10, choices=TYPE_CHOICES)
    title = models.CharField(max_length=200, verbose_name='실적 제목')
    content = models.TextField(verbose_name='연구활동 내용 및 상세 설명')
    equity_share = models.DecimalField(max_digits=5, decimal_places=2, default=0.0, verbose_name='부여 지분율 (%)')
    is_approved = models.BooleanField(default=False, verbose_name='팀장 승인 여부')
    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        if self.is_approved and self.equity_share > 0:
            current_total = Contribution.objects.filter(lab=self.lab, is_approved=True).exclude(pk=self.pk).aggregate(total=Sum('equity_share'))['total'] or 0.0
            if float(current_total) + float(self.equity_share) > 100.0:
                raise ValidationError(f"지분율 합계가 100%를 초과할 수 없습니다. (현재 남아있는 지분율: {100.0 - float(current_total):.2f}%)")

    def __str__(self):
        status_str = f"승인됨 ({self.equity_share}%)" if self.is_approved else "대기중"
        return f"[{self.get_type_display()}] {self.title} - {self.researcher.username} ({status_str})"


# 8. 지분 변경 이력 관리 (Audit Log - Append-Only)
class EquityHistory(models.Model):
    lab = models.ForeignKey(Lab, on_delete=models.PROTECT, related_name='equity_histories')
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name='equity_histories')
    contribution = models.ForeignKey(Contribution, on_delete=models.SET_NULL, null=True, blank=True)
    granted_equity = models.DecimalField(max_digits=5, decimal_places=2, verbose_name='부여 지분율 (%)')
    granted_at = models.DateTimeField(auto_now_add=True, verbose_name='부여 일시')
    reason = models.CharField(max_length=255, verbose_name='사유/기여 내용 Summary')

    class Meta:
        ordering = ['-granted_at']
        verbose_name_plural = 'Equity Histories'

    def __str__(self):
        return f"[AuditLog] {self.lab.title} -> {self.user.username}: +{self.granted_equity}% ({self.granted_at.strftime('%Y-%m-%d %H:%M')})"


# 9. 주문 및 주문 항목 모델
class Order(models.Model):
    STATUS_CHOICES = (
        ('COMPLETED', '결제 완료'),
        ('CANCELLED', '취소됨'),
    )
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders')
    total_amount = models.DecimalField(max_digits=12, decimal_places=0, default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='COMPLETED')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Order #{self.id} - {self.user.username} ({int(self.total_amount):,}원)"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.IntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=0)

    def total_price(self):
        return self.quantity * self.unit_price

    def __str__(self):
        return f"{self.product.name} x {self.quantity}"


# 10. 이익 정산 기록 모델
class ProfitSettlement(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='settlements', null=True, blank=True)
    lab = models.ForeignKey(Lab, on_delete=models.CASCADE, related_name='settlements')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity_sold = models.IntegerField(default=1)
    total_revenue = models.DecimalField(max_digits=12, decimal_places=0, verbose_name='총 매출액 (원)')
    raw_cost = models.DecimalField(max_digits=12, decimal_places=0, verbose_name='원가 (원)')
    oem_cost = models.DecimalField(max_digits=12, decimal_places=0, verbose_name='위탁제조비 (원)')
    platform_fee = models.DecimalField(max_digits=12, decimal_places=0, verbose_name='플랫폼 수수료 (원)')
    net_profit = models.DecimalField(max_digits=12, decimal_places=0, verbose_name='순이익 (원)')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Settlement #{self.id} - {self.product.name} (순이익: {int(self.net_profit):,}원)"


# 11. 개별 연구원 정산금 분배 모델
class ProfitPayout(models.Model):
    settlement = models.ForeignKey(ProfitSettlement, on_delete=models.CASCADE, related_name='payouts')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='payouts')
    equity_share = models.DecimalField(max_digits=5, decimal_places=2, verbose_name='지분율 (%)')
    payout_amount = models.DecimalField(max_digits=12, decimal_places=0, verbose_name='개별 정산금 (원)')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Payout -> {self.user.username} ({self.equity_share}%): {int(self.payout_amount):,}원"
