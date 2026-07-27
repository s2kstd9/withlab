from decimal import Decimal
from django.db import transaction
from django.core.exceptions import ValidationError
from django.db.models import Sum
from .models import Lab, Contribution, EquityHistory, ProfitSettlement, ProfitPayout, OrderItem

class EquityEngineService:
    """
    지분 승인 및 무결성 이력 관리 (Audit Log Engine)
    - Append-Only EquityHistory 기록
    - 총합 100% 이하 Validation 검증
    """

    @staticmethod
    @transaction.atomic
    def approve_contribution(contribution: Contribution, granted_equity: Decimal, reason: str = ""):
        lab = contribution.lab

        # 현재 승인된 타 실적들의 지분 합계
        existing_approved_total = Contribution.objects.filter(
            lab=lab,
            is_approved=True
        ).exclude(pk=contribution.pk).aggregate(total=Sum('equity_share'))['total'] or Decimal('0.0')

        new_total = existing_approved_total + Decimal(str(granted_equity))

        if new_total > Decimal('100.0'):
            remaining = Decimal('100.0') - existing_approved_total
            raise ValidationError(
                f"지분 승인 실패: 총 지분율이 100%를 초과할 수 없습니다. "
                f"(현재 남은 지분율: {remaining:.2f}%, 요청 지분율: {granted_equity:.2f}%)"
            )

        # 1. Contribution 모델 업데이트
        contribution.equity_share = Decimal(str(granted_equity))
        contribution.is_approved = True
        contribution.save()

        # 2. Append-Only Audit Log 기록 (EquityHistory)
        audit_reason = reason if reason else f"연구실적 승인 [{contribution.get_type_display()}]: {contribution.title}"
        history = EquityHistory.objects.create(
            lab=lab,
            user=contribution.researcher,
            contribution=contribution,
            granted_equity=Decimal(str(granted_equity)),
            reason=audit_reason
        )

        return contribution, history


class ProfitSettlementEngineService:
    """
    내부 이익 정산 엔진 (Profit Distribution Engine)
    - 화면에 수식이나 전용 메뉴가 직접 노출되지 않는 내부 비공개 처리 전용 엔진
    공식:
    1) 순이익 = 총 매출액 - (원가 + 위탁제조비 + 플랫폼 수수료)
    2) 개별 정산금 = 순이익 * (개인 부여 지분율 / 100)
    """

    @staticmethod
    @transaction.atomic
    def process_order_settlement(order):
        settlements = []

        for item in order.items.all():
            product = item.product
            lab = product.lab

            if not lab:
                continue

            quantity = item.quantity
            unit_price = product.price

            total_revenue = quantity * unit_price
            raw_cost = quantity * product.cost_price
            oem_cost = quantity * product.oem_cost_per_unit
            platform_fee = total_revenue * (product.platform_fee_rate / Decimal('100'))

            net_profit = total_revenue - (raw_cost + oem_cost + platform_fee)

            # 내부 정산 기록
            settlement = ProfitSettlement.objects.create(
                order=order,
                lab=lab,
                product=product,
                quantity_sold=quantity,
                total_revenue=total_revenue,
                raw_cost=raw_cost,
                oem_cost=oem_cost,
                platform_fee=platform_fee,
                net_profit=net_profit
            )

            # 지분 보유 연구원별 정산금 자동 계산 및 마일리지 적립
            approved_contributions = Contribution.objects.filter(lab=lab, is_approved=True, equity_share__gt=0)
            user_equity_map = {}

            for c in approved_contributions:
                user_equity_map[c.researcher] = user_equity_map.get(c.researcher, Decimal('0.0')) + c.equity_share

            for user, equity_share in user_equity_map.items():
                payout_amount = net_profit * (equity_share / Decimal('100.0'))
                ProfitPayout.objects.create(
                    settlement=settlement,
                    user=user,
                    equity_share=equity_share,
                    payout_amount=payout_amount
                )
                # 유저 내부 마일리지/정산금 적립
                user.mileage += payout_amount
                user.save()

            settlements.append(settlement)

        return settlements
