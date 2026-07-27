from decimal import Decimal
from django.test import TestCase
from django.core.exceptions import ValidationError
from core.models import User, Category, Product, Lab, Contribution, EquityHistory, Order, OrderItem
from core.services import EquityEngineService, ProfitSettlementEngineService

class WithLabPlatformTestCase(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_user(username='admin_univ', role='ADMIN', password='password123')
        self.leader = User.objects.create_user(username='leader_kim', role='LEADER', password='password123')
        self.researcher1 = User.objects.create_user(username='researcher_lee', role='RESEARCHER', password='password123')
        self.researcher2 = User.objects.create_user(username='researcher_park', role='RESEARCHER', password='password123')
        self.member = User.objects.create_user(username='member_choi', role='MEMBER', password='password123')

        self.category = Category.objects.create(name='완성품 화장품', slug='finished')

        self.lab = Lab.objects.create(
            owner=self.leader,
            title='센텔라 아시아티카 앰플 연구실',
            description='테스트 연구방',
            recipe_info='센텔라 95%',
            is_public=True,
            status='COMMERCIALIZED'
        )

        self.product = Product.objects.create(
            category=self.category,
            lab=self.lab,
            product_type='FINISHED',
            name='센텔라 95% 앰플',
            subtitle='피부 진정',
            price=Decimal('30000'),
            cost_price=Decimal('5000'),
            oem_cost_per_unit=Decimal('5000'),
            platform_fee_rate=Decimal('10.0'),
            stock=100,
            is_approved_for_sale=True,
            approval_status='APPROVED'
        )

    def test_rbac_roles(self):
        self.assertTrue(self.admin_user.is_admin_role())
        self.assertTrue(self.leader.is_leader_role())
        self.assertTrue(self.researcher1.is_researcher_role())
        self.assertFalse(self.member.is_researcher_role())

    def test_product_approval_workflow(self):
        # Create unapproved product
        new_prod = Product.objects.create(
            category=self.category,
            lab=self.lab,
            product_type='FINISHED',
            name='신규 펩타이드 세럼',
            price=Decimal('35000'),
            is_approved_for_sale=False,
            approval_status='PENDING'
        )
        self.assertFalse(new_prod.is_approved_for_sale)

        # Admin approves
        new_prod.is_approved_for_sale = True
        new_prod.approval_status = 'APPROVED'
        new_prod.save()

        self.assertTrue(new_prod.is_approved_for_sale)

    def test_equity_approval_and_audit_log(self):
        c1 = Contribution.objects.create(
            lab=self.lab,
            researcher=self.researcher1,
            type='EXPERIMENT',
            title='포뮬레이션 시험',
            content='점도 테스트 완료',
            equity_share=Decimal('0.0')
        )

        EquityEngineService.approve_contribution(c1, Decimal('40.0'), "실험 승인")
        self.assertEqual(c1.equity_share, Decimal('40.0'))
        self.assertTrue(c1.is_approved)

        history = EquityHistory.objects.filter(lab=self.lab, user=self.researcher1).first()
        self.assertIsNotNone(history)
        self.assertEqual(history.granted_equity, Decimal('40.0'))

        # Test equity limit exceeding 100%
        c2 = Contribution.objects.create(
            lab=self.lab,
            researcher=self.researcher2,
            type='INVESTIGATION',
            title='시장조사',
            content='시장 분석',
            equity_share=Decimal('0.0')
        )

        with self.assertRaises(ValidationError):
            EquityEngineService.approve_contribution(c2, Decimal('70.0'), "과도한 지분 요청")

    def test_internal_profit_settlement_engine(self):
        c1 = Contribution.objects.create(
            lab=self.lab,
            researcher=self.researcher1,
            type='EXPERIMENT',
            title='포뮬레이션 시험',
            content='시험 완료',
            equity_share=Decimal('0.0')
        )
        EquityEngineService.approve_contribution(c1, Decimal('50.0'), "50% 승인")

        order = Order.objects.create(user=self.member, total_amount=Decimal('30000'), status='COMPLETED')
        OrderItem.objects.create(order=order, product=self.product, quantity=1, unit_price=self.product.price)

        settlements = ProfitSettlementEngineService.process_order_settlement(order)
        self.assertEqual(len(settlements), 1)

        settlement = settlements[0]
        # Revenue = 30000, Raw = 5000, OEM = 5000, Fee = 3000 -> Net = 17000
        self.assertEqual(settlement.net_profit, Decimal('17000'))

        self.researcher1.refresh_from_db()
        # 50% of 17000 = 8500
        self.assertEqual(self.researcher1.mileage, Decimal('8500'))
