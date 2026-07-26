from decimal import Decimal
from django.test import TestCase
from django.core.exceptions import ValidationError
from core.models import User, Category, Product, Lab, LabMember, OemRequest, Contribution, EquityHistory, Order, OrderItem, ProfitSettlement, ProfitPayout
from core.services import EquityEngineService, ProfitSettlementEngineService

class PlatformLogicTestCase(TestCase):

    def setUp(self):
        # 1. 테스트 사용자 생성
        self.admin = User.objects.create_user(username='admin', role='ADMIN', email='admin@univ.ac.kr')
        self.leader = User.objects.create_user(username='leader', role='LEADER', email='leader@lab.com')
        self.researcher1 = User.objects.create_user(username='researcher1', role='RESEARCHER', email='r1@lab.com')
        self.researcher2 = User.objects.create_user(username='researcher2', role='RESEARCHER', email='r2@lab.com')
        self.member = User.objects.create_user(username='member', role='MEMBER', email='member@gmail.com')

        # 2. 카테고리 및 연구방 생성
        self.cat = Category.objects.create(name='완성품', slug='finished')
        self.lab = Lab.objects.create(
            owner=self.leader,
            title='테스트 시카 앰플 연구방',
            description='테스트 설명',
            recipe_info='시카 90% + 히알루론산 10%'
        )

        # 3. 상품 생성
        self.product = Product.objects.create(
            category=self.cat,
            lab=self.lab,
            product_type='FINISHED',
            name='[오픈R&D] 시카 진정 앰플',
            price=Decimal('30000'),
            cost_price=Decimal('5000'),
            oem_cost_per_unit=Decimal('7000'),
            platform_fee_rate=Decimal('10.0') # 3,000원 수수료
        )

    def test_user_roles(self):
        self.assertTrue(self.admin.is_admin_role())
        self.assertTrue(self.leader.is_leader_role())
        self.assertTrue(self.researcher1.is_researcher_role())
        self.assertFalse(self.member.is_researcher_role())

    def test_equity_validation_and_audit_history(self):
        """지분율 100% 초과 방지 검증 및 Append-Only Audit Log 기록 테스트"""
        c1 = Contribution.objects.create(
            lab=self.lab,
            researcher=self.researcher1,
            type='EXPERIMENT',
            title='포뮬레이션 성공',
            content='실험 증빙'
        )

        # 60% 지분 승인
        c1_updated, history1 = EquityEngineService.approve_contribution(c1, Decimal('60.0'), "실험 성과 승인")
        self.assertTrue(c1_updated.is_approved)
        self.assertEqual(c1_updated.equity_share, Decimal('60.0'))
        self.assertEqual(EquityHistory.objects.count(), 1)
        self.assertEqual(history1.granted_equity, Decimal('60.0'))

        # 초과 지분 승인 시도 (이미 60% 승인되었으므로 50% 지분 승인 시 에러 발생해야 함)
        c2 = Contribution.objects.create(
            lab=self.lab,
            researcher=self.researcher2,
            type='PROMOTION',
            title='바이럴 마케팅',
            content='홍보 증빙'
        )

        with self.assertRaises(ValidationError):
            EquityEngineService.approve_contribution(c2, Decimal('50.0'), "초과 지분 시도")

        # 40% 승인은 정상적으로 성공해야 함
        c2_updated, history2 = EquityEngineService.approve_contribution(c2, Decimal('40.0'), "정상 남아있는 40% 승인")
        self.assertEqual(c2_updated.equity_share, Decimal('40.0'))
        self.assertEqual(EquityHistory.objects.count(), 2)
        self.assertEqual(self.lab.get_total_assigned_equity(), Decimal('100.0'))
        self.assertEqual(self.lab.get_remaining_equity(), 0.0)

    def test_profit_settlement_engine(self):
        """이익 정산 엔진 (순이익 계산 및 지분율 분배) 테스트"""
        # 1. 지분 부여 (연구원1: 30%, 연구원2: 20%)
        c1 = Contribution.objects.create(lab=self.lab, researcher=self.researcher1, type='EXPERIMENT', title='실험', content='내용')
        c2 = Contribution.objects.create(lab=self.lab, researcher=self.researcher2, type='PROMOTION', title='홍보', content='내용')
        EquityEngineService.approve_contribution(c1, Decimal('30.0'))
        EquityEngineService.approve_contribution(c2, Decimal('20.0'))

        # 2. 2개 구매 주문 생성 (매출 = 60,000원)
        # 개당: 매출=30,000원, 원가=5,000원, 위탁제조비=7,000원, 수수료(10%)=3,000원 => 순이익 = 15,000원
        # 총 2개: 매출=60,000원, 원가=10,000원, 위탁비=14,000원, 수수료=6,000원 => 총 순이익 = 30,000원
        order = Order.objects.create(user=self.member, total_amount=Decimal('60000'))
        OrderItem.objects.create(order=order, product=self.product, quantity=2, unit_price=Decimal('30000'))

        # 3. 정산 엔진 실행
        settlements = ProfitSettlementEngineService.process_order_settlement(order)
        self.assertEqual(len(settlements), 1)

        settlement = settlements[0]
        self.assertEqual(settlement.total_revenue, Decimal('60000'))
        self.assertEqual(settlement.raw_cost, Decimal('10000'))
        self.assertEqual(settlement.oem_cost, Decimal('14000'))
        self.assertEqual(settlement.platform_fee, Decimal('6000'))
        self.assertEqual(settlement.net_profit, Decimal('30000')) # 60000 - (10000+14000+6000) = 30,000원

        # 4. 연구원 개별 정산금 배분 검증
        payouts = ProfitPayout.objects.filter(settlement=settlement)
        self.assertEqual(payouts.count(), 2)

        payout_r1 = payouts.get(user=self.researcher1)
        payout_r2 = payouts.get(user=self.researcher2)

        # 연구원1 (30%): 30,000 * 0.30 = 9,000원
        self.assertEqual(payout_r1.payout_amount, Decimal('9000'))

        # 연구원2 (20%): 30,000 * 0.20 = 6,000원
        self.assertEqual(payout_r2.payout_amount, Decimal('6000'))
