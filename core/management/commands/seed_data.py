from decimal import Decimal
from django.core.management.base import BaseCommand
from core.models import User, Category, Product, Lab, LabMember, OemRequest, Contribution, EquityHistory, Order, OrderItem
from core.services import ProfitSettlementEngineService

class Command(BaseCommand):
    help = '플랫폼 시연용 더미 데이터 생성'

    def handle(self, *args, **options):
        self.stdout.write("기존 데이터 초기화 및 데모 데이터 시딩 시작...")

        # 1. 카테고리 생성
        cat_finished, _ = Category.objects.get_or_create(slug='finished', defaults={'name': '완성품 화장품', 'description': '오픈 R&D에서 개발 검증된 완제품'})
        cat_raw, _ = Category.objects.get_or_create(slug='raw-materials', defaults={'name': '화장품 원료', 'description': '공개 레시피 기반 고순도 소량 원료'})
        cat_diy, _ = Category.objects.get_or_create(slug='diy-kits', defaults={'name': 'DIY 키트 & 도구', 'description': '직접 제조해보는 소셜 R&D 키트'})

        # 2. 사용자 계정 생성 (고정 시연 계정 - 비밀번호: password123)
        admin_user, _ = User.objects.get_or_create(
            username='admin_univ',
            defaults={
                'role': 'ADMIN',
                'email': 'admin@univ.ac.kr',
                'bio': '한국뷰티바이오 대학연구소 총괄 관리자',
                'bank_account': '국민은행 123456-04-987654',
                'is_staff': True,
                'is_superuser': True,
            }
        )
        admin_user.set_password('password123')
        admin_user.save()

        leader_user, _ = User.objects.get_or_create(
            username='leader_kim',
            defaults={
                'role': 'LEADER',
                'email': 'kim@openlab.com',
                'bio': '시카 앰플 전문 수석 연구팀장',
                'bank_account': '신한은행 110-345-678901',
            }
        )
        leader_user.set_password('password123')
        leader_user.save()

        researcher1, _ = User.objects.get_or_create(
            username='researcher_lee',
            defaults={
                'role': 'RESEARCHER',
                'email': 'lee@openlab.com',
                'bio': '천연 추출물 배합 및 성분 포뮬레이션 연구원',
                'bank_account': '우리은행 1002-888-777666',
            }
        )
        researcher1.set_password('password123')
        researcher1.save()

        researcher2, _ = User.objects.get_or_create(
            username='researcher_park',
            defaults={
                'role': 'RESEARCHER',
                'email': 'park@openlab.com',
                'bio': '뷰티 시장조사 및 커뮤니티 마케팅 담당 연구원',
                'bank_account': '카카오뱅크 3333-01-234567',
            }
        )
        researcher2.set_password('password123')
        researcher2.save()

        member_user, _ = User.objects.get_or_create(
            username='member_choi',
            defaults={
                'role': 'MEMBER',
                'email': 'choi@gmail.com',
                'bio': '스킨케어에 관심이 많은 뷰티 회원',
            }
        )
        member_user.set_password('password123')
        member_user.save()

        self.stdout.write(" 고정 시연용 계정 5개 생성 완료!")

        # 3. Virtual Lab 생성 (공개/비공개)
        lab1, _ = Lab.objects.get_or_create(
            title='센텔라 아시아티카 95% 고농축 진정 앰플 연구실',
            defaults={
                'owner': leader_user,
                'description': '자극받은 피부 장벽을 급속 진정시키기 위한 소셜 R&D 프로젝트입니다. 소비자와 연구원의 집단지성으로 유효성분 최적 비율을 도출합니다.',
                'recipe_info': '병풀추출물 95% + 히알루론산 3% + 마데카소사이드 2%\nPh 5.5 약산성 포뮬러.',
                'target_effect': '민감성 피부 붉은기 개선 & 피부 장벽 강화',
                'is_public': True,
                'status': 'COMMERCIALIZED',
                'image_url': 'https://images.unsplash.com/photo-1608248597263-000796df9c11?auto=format&fit=crop&w=600&q=80',
            }
        )

        lab2, _ = Lab.objects.get_or_create(
            title='바이오 펩타이드 주름 개선 리프팅 세럼 연구실',
            defaults={
                'owner': leader_user,
                'description': '대학 연구소 바이오 기술로 개발한 5종 펩타이드 복합체를 적용하여 안티에이징 탄력 케어 세럼을 공동 제작합니다.',
                'recipe_info': '아세틸헥사펩타이드-8 10ppm + 앰플 베이스 80% + 세라마이드 NP 5%',
                'target_effect': '눈가/팔자 주름 집중 케어 및 안면 리프팅',
                'is_public': True,
                'status': 'IN_PRODUCTION',
                'image_url': 'https://images.unsplash.com/photo-1620916566398-39f1143ab7be?auto=format&fit=crop&w=600&q=80',
            }
        )

        # 4. Lab Member 연결
        LabMember.objects.get_or_create(lab=lab1, user=researcher1, defaults={'status': 'APPROVED', 'message': '배합 비율 실험 담당하겠습니다.'})
        LabMember.objects.get_or_create(lab=lab1, user=researcher2, defaults={'status': 'APPROVED', 'message': '시장조사 및 사용자 리뷰 분석을 담당합니다.'})

        # 5. 연구실적 및 지분 부여 (Contribution & Equity: INVESTIGATION 포함)
        c1, c1_created = Contribution.objects.get_or_create(
            lab=lab1,
            title='센텔라 추출물과 히알루론산 최적 점도 포뮬레이션 시험 완료',
            defaults={
                'researcher': researcher1,
                'type': 'EXPERIMENT',
                'content': '3가지 샘플 점도 테스트 및 유효성분 안정성 모니터링 결과 히알루론산 3% 비율이 흡수율 최적이었습니다.',
                'equity_share': Decimal('25.0'),
                'is_approved': True,
            }
        )

        c2, c2_created = Contribution.objects.get_or_create(
            lab=lab1,
            title='20-30대 여성 타깃 민감성 스킨케어 시장조사 및 타깃 설정',
            defaults={
                'researcher': researcher2,
                'type': 'INVESTIGATION',
                'content': '뷰티 커뮤니티 500명 심층 조사 및 경쟁사 15종 성분 비교 분석 보고서 작성 완료.',
                'equity_share': Decimal('15.0'),
                'is_approved': True,
            }
        )

        if c1_created:
            EquityHistory.objects.get_or_create(
                lab=lab1, user=researcher1, contribution=c1,
                defaults={'granted_equity': Decimal('25.0'), 'reason': '포뮬레이션 실험 기여 승인'}
            )
        if c2_created:
            EquityHistory.objects.get_or_create(
                lab=lab1, user=researcher2, contribution=c2,
                defaults={'granted_equity': Decimal('15.0'), 'reason': '시장조사 분석 및 타깃 보고서 기여 승인'}
            )

        EquityHistory.objects.get_or_create(
            lab=lab1, user=leader_user, contribution=None,
            defaults={'granted_equity': Decimal('60.0'), 'reason': '연구팀장(Lab Owner) 총괄 프로젝트 개설 및 초기 지분 보유'}
        )

        # 6. OEM Request
        OemRequest.objects.get_or_create(
            lab=lab1,
            defaults={
                'requester': leader_user,
                'batch_quantity': 500,
                'request_notes': '유리 스포이드 용기 50ml 사양 무균 제조 요청',
                'status': 'DELIVERED',
                'estimated_material_cost': Decimal('2500000'),
                'estimated_production_cost': Decimal('1500000'),
                'estimated_delivery': '2026-06-30',
                'admin_notes': '대학 연구실 무균 설비 제조 승인 및 완제품 전달 완료.',
            }
        )

        # 7. 상품 등록 (승인 완료 상태)
        p1, _ = Product.objects.get_or_create(
            name='[오픈R&D 완제품] 센텔라 95% 릴리프 진정 앰플 50ml',
            defaults={
                'category': cat_finished,
                'lab': lab1,
                'product_type': 'FINISHED',
                'subtitle': '대학 연구소와 뷰티 집단지성이 완성한 피부 장벽 릴리프 앰플',
                'price': Decimal('32000'),
                'cost_price': Decimal('5000'),
                'oem_cost_per_unit': Decimal('8000'),
                'platform_fee_rate': Decimal('10.0'),
                'stock': 420,
                'image_url': 'https://images.unsplash.com/photo-1608248597263-000796df9c11?auto=format&fit=crop&w=600&q=80',
                'recipe_details': '병풀추출물 95% + 히알루론산 3% + 마데카소사이드 2%',
                'expected_effect': '피부 진정, 장벽 개선, 약산성 밸런스 유지',
                'is_approved_for_sale': True,
                'approval_status': 'APPROVED',
                'approval_notes': '대학 연구소 피부자극 0.00 피부 무균 안전성 테스트 합격판정.',
            }
        )

        p2, _ = Product.objects.get_or_create(
            name='[DIY 원료] 고순도 센텔라 아시아티카 원액 100ml',
            defaults={
                'category': cat_raw,
                'product_type': 'RAW_MATERIAL',
                'subtitle': '오픈 레시피 연구용 100% 동결건조 추출 원액',
                'price': Decimal('14000'),
                'cost_price': Decimal('4000'),
                'oem_cost_per_unit': Decimal('0'),
                'platform_fee_rate': Decimal('10.0'),
                'stock': 200,
                'image_url': 'https://images.unsplash.com/photo-1617897903246-719242758050?auto=format&fit=crop&w=600&q=80',
                'recipe_details': '센텔라 100% 원액',
                'expected_effect': 'DIY 토너 및 에센스 제조 원료',
                'is_approved_for_sale': True,
                'approval_status': 'APPROVED',
                'approval_notes': '고순도 화장품 원료 시험 검사 필증 완료.',
            }
        )

        # 8. 주문 및 내부 정산 실행
        order, order_created = Order.objects.get_or_create(
            user=member_user,
            total_amount=Decimal('96000'),
            defaults={'status': 'COMPLETED'}
        )
        if order_created:
            OrderItem.objects.create(order=order, product=p1, quantity=3, unit_price=p1.price)
            ProfitSettlementEngineService.process_order_settlement(order)

        self.stdout.write(self.style.SUCCESS(" 모든 더미 데이터 시딩이 성공적으로 완료되었습니다."))
