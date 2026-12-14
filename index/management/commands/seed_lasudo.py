from django.core.management.base import BaseCommand
from index.models import OrganizationConfig, CoreValue, WorkPrinciple, ImpactMetric, Cause


class Command(BaseCommand):
    help = "Seeds LASUDO organizational profile, values, principles, metrics, and strategic programmes"

    def handle(self, *args, **kwargs):
        OrganizationConfig.objects.update_or_create(
            pk=1,
            defaults={
                "name": "Ladders for Sustainable Development Organisation (LASUDO)",
                "tagline": "Building pathways to dignity, inclusion and sustainable livelihoods.",
                "who_we_are": (
                    "Ladders for Sustainable Development Organisation (LASUDO) is a community-rooted, non-profit "
                    "organisation established to help individuals, families and communities overcome barriers to "
                    "opportunity and build secure, dignified and resilient futures. Based in Balaka District, Malawi, "
                    "LASUDO prioritises people who are often excluded from development opportunities, including persons "
                    "with disabilities, women, children, young people and vulnerable households.\n\n"
                    "LASUDO combines community engagement, practical skills development, inclusion, local partnerships "
                    "and accountable programme delivery. Its approach seeks to move beyond short-term assistance by "
                    "strengthening people’s capabilities, access to services, livelihoods and participation in decisions "
                    "that affect their lives."
                ),
                "vision_statement": (
                    "A just, inclusive and resilient society in which every person has the opportunity, skills and "
                    "support to live with dignity and contribute to sustainable community development."
                ),
                "mission_statement": (
                    "To empower vulnerable and underserved people through inclusive education, disability rights and "
                    "participation, mental wellbeing, environmental stewardship and sustainable livelihoods, working with "
                    "communities and partners to deliver accountable, locally led solutions."
                ),
                "target_communities": (
                    "LASUDO prioritises persons with disabilities; women and girls; children and adolescents facing "
                    "protection or education barriers; young people; widows; low-income households; and communities "
                    "affected by environmental and livelihood shocks. Project eligibility is determined transparently "
                    "using needs-based criteria and non-discrimination principles."
                ),
                "geographic_focus": (
                    "LASUDO is based in Balaka District, Malawi, with an initial programme focus on Balaka and "
                    "surrounding communities. Expansion to other districts depends on demonstrated need, organisational "
                    "capacity, funding, local partnerships and applicable approvals."
                ),
                "email": "laddersforsustainabledevelopme@gmail.com",
                "phone": "+265 884 447 542",
                "address": "Balaka Depot - Balaka Debate Club Office, P.O. Box 261, Balaka, Malawi",
            },
        )

        values = [
            ("Dignity and respect", "Every person has equal worth and must be treated fairly.", "bi-heart-fill"),
            ("Inclusion and accessibility", "Remove barriers to meaningful participation, especially for persons with disabilities.", "bi-universal-access"),
            ("Integrity and accountability", "Manage resources honestly and report results transparently.", "bi-shield-check"),
            ("Community leadership", "Listen to communities and support locally owned solutions.", "bi-people-fill"),
            ("Equity and safeguarding", "Prevent discrimination, exploitation, abuse and harm.", "bi-person-check-fill"),
            ("Learning and innovation", "Use evidence, feedback and reflection to improve.", "bi-lightbulb-fill"),
            ("Sustainability", "Strengthen local capacity, partnerships and lasting benefits.", "bi-tree-fill"),
        ]
        for idx, (title, desc, icon) in enumerate(values, start=1):
            CoreValue.objects.update_or_create(title=title, defaults={"description": desc, "icon_class": icon, "order": idx})

        principles = [
            ("Community-led design", "Consult intended participants and local structures before designing activities."),
            ("Rights-based inclusion", "Identify and reduce physical, communication, attitudinal and institutional barriers."),
            ("Partnership", "Coordinate with district authorities, service providers, civil society and private actors."),
            ("Safeguarding", "Apply safer recruitment, codes of conduct, complaints channels and referral protocols."),
            ("Results and learning", "Establish baselines, targets, indicators and regular monitoring."),
            ("Value for money", "Budget realistically, procure fairly and document expenditure."),
            ("Sustainability", "Build local skills, ownership, maintenance plans and market connections."),
        ]
        for idx, (title, desc) in enumerate(principles, start=1):
            WorkPrinciple.objects.update_or_create(title=title, defaults={"description": desc, "order": idx})

        metrics = [
            ("Wheelchairs distributed to children with disabilities in Balaka", "25", "bi-universal-access", 1),
            ("Tricycles maintained for persons with disabilities", "10", "bi-tools", 2),
            ("Persons with disabilities supported with monthly income contributions", "60", "bi-people-fill", 3),
            ("Trees planted in Traditional Authority Nkaya (toward 10,000 target)", "3,000+", "bi-tree-fill", 4),
        ]
        for label, val, icon, order in metrics:
            ImpactMetric.objects.update_or_create(label=label, defaults={"value": val, "icon_class": icon, "order": order})

        programmes = [
            (
                "Disability Inclusion and Equal Participation",
                "Disability Rights",
                "Promoting the rights, independence and participation of persons with disabilities through accessible services and assistive-device support.",
                "Promote the rights, independence and participation of persons with disabilities through accessible services, assistive-device support and referrals, inclusive livelihoods, skills development, awareness and engagement with duty bearers.",
                True,
            ),
            (
                "Education, Child and Youth Development",
                "Education & Youth",
                "Supporting vulnerable children and young people, including orphans and street-connected children, to access education and mentorship.",
                "Support vulnerable children and young people, including orphans and street-connected children, to access education, learning materials, life skills, vocational pathways, mentorship and protective community environments.",
                True,
            ),
            (
                "Women’s Economic Empowerment and Livelihoods",
                "Economic Empowerment",
                "Strengthening women’s access to vocational and business skills, savings, financial literacy and inclusive income opportunities.",
                "Strengthen women’s access to vocational and business skills, savings, financial literacy, market linkages and inclusive income-generating opportunities, with deliberate attention to women with disabilities.",
                True,
            ),
            (
                "Mental Health and Psychosocial Wellbeing",
                "Health & Wellbeing",
                "Promoting mental health literacy, stigma reduction, peer and community support, and safe referral pathways.",
                "Promote mental health literacy, stigma reduction, peer and community support, psychosocial wellbeing and safe referral pathways to qualified service providers. LASUDO does not replace clinical care.",
                False,
            ),
            (
                "Environment and Climate Resilience",
                "Environment",
                "Mobilising communities for tree growing and survival, environmental education, and climate-smart resilience initiatives.",
                "Mobilise communities for tree growing and survival, environmental education, natural resource protection, climate-smart practices and locally appropriate resilience initiatives.",
                False,
            ),
            (
                "Community Development and Partnerships",
                "Partnerships",
                "Supporting community participation, volunteerism, local leadership, and collaboration with government and development partners.",
                "Support community participation, volunteerism, local leadership, referral networks and collaboration with government, civil society, private sector and development partners.",
                False,
            ),
        ]
        for title, cat, summary, desc, featured in programmes:
            Cause.objects.update_or_create(
                title=title,
                defaults={"category": cat, "summary": summary, "description": desc, "is_featured": featured},
            )

        self.stdout.write(self.style.SUCCESS("Successfully seeded LASUDO data!"))