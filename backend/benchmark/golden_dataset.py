"""
Golden dataset for benchmarking retrieval quality.

Contains sample Q&A pairs mapped to specific content in the sample documents.
Each entry has:
  - question: The query to test
  - expected_keywords: Keywords that should appear in relevant chunks
  - reference_text: The ground truth text passage
  - difficulty: easy / medium / hard
"""

GOLDEN_DATASET = [
    {
        "id": "q1",
        "question": "What types of personal data are collected?",
        "expected_keywords": [
            "personal data", "collect", "name", "email", "address",
        ],
        "reference_text": (
            "We collect the following types of personal data: your full name, "
            "email address, phone number, mailing address, and any other "
            "information you voluntarily provide through our forms."
        ),
        "difficulty": "easy",
        "source_doc": "privacy_policy.md",
    },
    {
        "id": "q2",
        "question": "How long is personal data retained?",
        "expected_keywords": [
            "retain", "retention", "period", "delete", "years",
        ],
        "reference_text": (
            "Personal data is retained for a maximum of 5 years from the date "
            "of last interaction. After this period, data is automatically "
            "purged from all systems including backups."
        ),
        "difficulty": "easy",
        "source_doc": "privacy_policy.md",
    },
    {
        "id": "q3",
        "question": "What encryption standards are used for data at rest?",
        "expected_keywords": [
            "encryption", "AES", "256", "at rest", "data",
        ],
        "reference_text": (
            "All data at rest is encrypted using AES-256-GCM encryption. "
            "Encryption keys are rotated every 90 days and managed through "
            "a dedicated key management service."
        ),
        "difficulty": "medium",
        "source_doc": "technical_spec.md",
    },
    {
        "id": "q4",
        "question": "What is the system architecture for the API layer?",
        "expected_keywords": [
            "API", "REST", "microservice", "gateway", "authentication",
        ],
        "reference_text": (
            "The API layer follows a RESTful microservices architecture with "
            "an API gateway handling authentication, rate limiting, and request "
            "routing. Each microservice is independently deployable and "
            "communicates via gRPC for internal service-to-service calls."
        ),
        "difficulty": "medium",
        "source_doc": "technical_spec.md",
    },
    {
        "id": "q5",
        "question": "Under what circumstances can user data be shared with third parties?",
        "expected_keywords": [
            "third party", "share", "consent", "legal", "law enforcement",
        ],
        "reference_text": (
            "User data may only be shared with third parties under the following "
            "circumstances: (1) with explicit written consent from the user, "
            "(2) when required by law or valid legal process, (3) to protect "
            "our legal rights, or (4) with service providers who have signed "
            "data processing agreements."
        ),
        "difficulty": "hard",
        "source_doc": "privacy_policy.md",
    },
    {
        "id": "q6",
        "question": "What are the performance benchmarks for the database layer?",
        "expected_keywords": [
            "performance", "latency", "throughput", "database", "query",
        ],
        "reference_text": (
            "The database layer is designed to achieve: read latency under "
            "10ms at p99, write throughput of 50,000 operations per second, "
            "and query response times under 100ms for complex aggregation "
            "queries involving up to 10 million records."
        ),
        "difficulty": "hard",
        "source_doc": "technical_spec.md",
    },
    {
        "id": "q7",
        "question": "What rights do users have regarding their data?",
        "expected_keywords": [
            "rights", "access", "delete", "portability", "rectification",
        ],
        "reference_text": (
            "Users have the following rights regarding their personal data: "
            "the right to access, the right to rectification, the right to "
            "erasure (right to be forgotten), the right to data portability, "
            "the right to restrict processing, and the right to object to "
            "automated decision-making."
        ),
        "difficulty": "medium",
        "source_doc": "privacy_policy.md",
    },
    {
        "id": "q8",
        "question": "How does the system handle disaster recovery?",
        "expected_keywords": [
            "disaster", "recovery", "backup", "failover", "RTO", "RPO",
        ],
        "reference_text": (
            "The disaster recovery plan targets a Recovery Time Objective (RTO) "
            "of 4 hours and a Recovery Point Objective (RPO) of 1 hour. "
            "Automated backups are performed every 30 minutes to a "
            "geographically separate region. Failover is automated through "
            "health check monitoring."
        ),
        "difficulty": "hard",
        "source_doc": "technical_spec.md",
    },
]


def get_golden_dataset():
    """Return the golden dataset."""
    return GOLDEN_DATASET


def get_questions_by_difficulty(difficulty: str):
    """Filter golden dataset by difficulty level."""
    return [q for q in GOLDEN_DATASET if q["difficulty"] == difficulty]
