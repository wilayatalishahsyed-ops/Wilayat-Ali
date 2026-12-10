from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Experience, ProfileInfo, Project, Service, Skill

PROFILE = {
    "name": "Syed Wilayat Ali Shah",
    "title": "eBay Consultant | AI FDE | E-commerce Professional",
    "location": "Pakistan",
    "intro": (
        "I help businesses grow through e-commerce solutions, eBay account management, "
        "product research, listing optimization, and AI-powered digital solutions. I am "
        "also developing my expertise in modern web technologies and AI-driven applications."
    ),
    "about": (
        "My name is Syed Wilayat Ali Shah. I am an eBay consultant and e-commerce professional "
        "from Pakistan. I work on eBay account management, product research, product listing "
        "optimization, and customer service.\\n\\n"
        "I am also developing my skills in AI-powered development and modern web technologies "
        "through Full-Stack Development training. My goal is to combine e-commerce expertise "
        "with AI and software development to build practical digital solutions."
    ),
    "career_goals": (
        "My goal is to combine e-commerce experience with AI and software development to build "
        "practical digital solutions for businesses and clients around the world."
    ),
    "profile_image_url": "/assets/profile.jpg",
    "social_links": {
        "facebook": "https://www.facebook.com/share/1PZepeQU3E/",
        "linkedin": (
            "https://www.linkedin.com/in/syed-wilayat-ali-shah-934818257"
            "?utm_source=share_via&utm_content=profile&utm_medium=member_android"
        ),
        "whatsapp": "https://wa.me/923445175037",
        "email": "wilayatalishahsyed@gmail.com",
    },
}

PROJECTS = [
    {
        "title": "Noor Foods",
        "description": (
            "A modern food e-commerce website with product management, categories, orders, "
            "database integration, and admin functionality."
        ),
        "technologies": ["E-commerce", "Database integration", "Admin tools"],
    },
    {
        "title": "Sunochitral",
        "description": (
            "A digital platform for sharing news, culture, and community updates from Chitral."
        ),
        "technologies": ["News", "Community", "Digital platform"],
    },
    {
        "title": "Hope Chemicals",
        "description": (
            "Digital marketing, social media content creation, product promotion, and online "
            "brand presentation for Hope Chemicals Pvt. Ltd. and its Cleanfree brand."
        ),
        "technologies": ["Digital marketing", "Canva", "CapCut"],
    },
]

SKILLS = {
    "E-commerce & eBay": [
        "eBay Account Management", "eBay Product Research", "Product Listing Optimization",
        "Dropshipping", "Product Sourcing", "Order Management", "Customer Service",
        "eBay Seller Hub",
    ],
    "AI & Development": [
        "AI Tools", "AI-Powered Development", "HTML", "CSS", "JavaScript", "Python",
        "FastAPI", "REST APIs", "PostgreSQL", "Git and GitHub",
    ],
    "Creative Skills": [
        "Canva", "CapCut", "Social Media Content Creation", "Digital Marketing",
    ],
}

SERVICES = [
    ("eBay Account Management", "Organized day-to-day account support, order workflows, and seller operations.", "store"),
    ("eBay Account Setup", "Practical setup support to help prepare your eBay seller account for business.", "settings"),
    ("eBay Product Research", "Product research support focused on market fit, competition, and sourcing possibilities.", "search"),
    ("eBay Product Listing", "Clear, customer-focused product titles, descriptions, and listing details.", "edit"),
    ("Dropshipping Support", "Operational support for product selection, listing workflows, and order coordination.", "box"),
    ("Product Sourcing", "Research and coordination support to help identify suitable product sourcing options.", "globe"),
    ("Customer Service", "Responsive, professional customer communication and order-related assistance.", "chat"),
    ("E-commerce Consultation", "Practical guidance for e-commerce operations, marketplace workflows, and growth priorities.", "chart"),
    ("AI-Powered Digital Solutions", "Support exploring useful AI tools and digital workflows for everyday business needs.", "spark"),
    ("Website Development", "Responsive website development and API-connected experiences for business use.", "code"),
]

EXPERIENCE = [
    ("eBay Consulting and E-commerce Services", "Supporting marketplace operations through account management, product research, listing optimization, and customer service."),
    ("E-commerce Virtual Assistance", "Providing practical virtual support for online store workflows, order coordination, and product sourcing."),
    ("Social Media and Content Creation", "Creating social content and product promotion materials for business and brand presentation."),
    ("Full-Stack Development Training", "Developing practical skills in modern web technologies, APIs, databases, and AI-powered applications."),
]


def seed_site_content(session: Session) -> None:
    profile = session.scalar(select(ProfileInfo).limit(1))
    if profile is None:
        session.add(ProfileInfo(**PROFILE))
    else:
        profile.education = []

    legacy_project = session.scalar(select(Project).where(Project.title == "Gane Marketplace").limit(1))
    if legacy_project is not None:
        legacy_project.title = "Sunochitral"
        legacy_project.description = (
            "A digital platform for sharing news, culture, and community updates from Chitral."
        )
        legacy_project.technologies = ["News", "Community", "Digital platform"]

    if session.scalar(select(Project.id).limit(1)) is None:
        session.add_all(Project(**item, sort_order=index) for index, item in enumerate(PROJECTS))
    if session.scalar(select(Skill.id).limit(1)) is None:
        session.add_all(
            Skill(category=category, name=name, sort_order=index)
            for category, names in SKILLS.items()
            for index, name in enumerate(names)
        )
    if session.scalar(select(Service.id).limit(1)) is None:
        session.add_all(
            Service(title=title, description=description, icon=icon, sort_order=index)
            for index, (title, description, icon) in enumerate(SERVICES)
        )
    if session.scalar(select(Experience.id).limit(1)) is None:
        session.add_all(
            Experience(title=title, summary=summary, sort_order=index)
            for index, (title, summary) in enumerate(EXPERIENCE)
        )
    session.commit()

