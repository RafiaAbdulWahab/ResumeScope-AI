"""Shared lexicons for ATS scoring, keyword extraction and grounding checks."""

from __future__ import annotations

TECH_SKILLS: frozenset[str] = frozenset(
    {
        # Languages
        "python", "java", "javascript", "typescript", "c++", "c#", "c", "go", "golang",
        "rust", "ruby", "php", "swift", "kotlin", "scala", "r", "matlab", "perl", "bash",
        "shell", "powershell", "sql", "html", "css", "sass", "dart", "lua",
        # Web / backend / frontend
        "fastapi", "flask", "django", "express", "spring", "spring boot", "node.js", "nodejs",
        "react", "reactjs", "vue", "vuejs", "angular", "next.js", "svelte", "jquery",
        "graphql", "rest", "restful", "apis", "api", "microservices", "grpc", "websocket",
        "websockets", "asp.net", "rails", "laravel", "tailwind", "bootstrap", "redux",
        # Data / ML / AI
        "pandas", "numpy", "scipy", "scikit-learn", "sklearn", "pytorch", "tensorflow",
        "keras", "xgboost", "lightgbm", "catboost", "spark", "pyspark", "hadoop", "hive",
        "airflow", "dbt", "kafka", "flink", "databricks", "snowflake", "bigquery",
        "redshift", "matplotlib", "seaborn", "plotly", "tableau", "power bi", "powerbi",
        "looker", "excel", "etl", "elt", "data warehouse", "data pipelines", "machine learning",
        "deep learning", "nlp", "llm", "llms", "rag", "embeddings", "computer vision",
        "statistical modeling", "a/b testing", "feature engineering", "mlops",
        # Cloud / infra / DevOps
        "aws", "azure", "gcp", "google cloud", "docker", "kubernetes", "k8s", "terraform",
        "ansible", "jenkins", "github actions", "gitlab ci", "ci/cd", "linux", "unix",
        "nginx", "prometheus", "grafana", "datadog", "helm", "serverless",
        "lambda", "ec2", "s3", "rds", "cloudformation", "vpc",
        # Databases / caching / search
        "postgresql", "postgres", "mysql", "mariadb", "sqlite", "mongodb", "dynamodb",
        "cassandra", "redis", "memcached", "elasticsearch", "opensearch", "neo4j",
        "oracle", "sql server", "mssql", "clickhouse", "pinecone", "qdrant",
        # Testing / tooling / practices
        "git", "github", "gitlab", "bitbucket", "jira", "confluence", "pytest",
        "unittest", "jest", "cypress", "selenium", "playwright", "postman", "swagger",
        "openapi", "sonarqube", "agile", "scrum", "kanban", "tdd", "oop",
        "unit testing", "code review", "ci", "cd", "json", "yaml", "xml", "protobuf",
        "pandas", "scikit", "openai", "gemini", "langchain", "huggingface",
    }
)

SOFT_SKILLS: frozenset[str] = frozenset(
    {
        "communication", "leadership", "collaboration", "mentoring", "mentorship",
        "problem solving", "analytical", "teamwork", "stakeholder management",
        "time management", "adaptability", "critical thinking", "presentation",
        "cross-functional", "ownership", "strategic thinking",
    }
)

ACTION_VERBS: frozenset[str] = frozenset(
    {
        "achieved", "accelerated", "administered", "analyzed", "architected", "automated",
        "built", "collaborated", "conducted", "configured", "created", "delivered",
        "deployed", "designed", "developed", "documented", "engineered", "established",
        "evaluated", "executed", "expanded", "extracted", "generated", "implemented",
        "improved", "increased", "initiated", "integrated", "launched", "led", "maintained",
        "managed", "migrated", "monitored", "optimized", "orchestrated", "partnered",
        "reduced", "refactored", "resolved", "scaled", "shipped", "streamlined",
        "supported", "tested", "trained", "transformed", "upgraded", "validated",
        "wrote", "mentored", "coordinated", "identified", "introduced", "standardized",
        "spearheaded", "drove", "owned", "produced", "protected", "published", "secured",
        "simplified", "solved", "structured", "troubleshot", "unified",
    }
)

WEAK_PHRASES: dict[str, str] = {
    "responsible for": "Led",
    "worked on": "Developed",
    "worked with": "Collaborated with",
    "helped with": "Contributed to",
    "helped to": "Contributed to",
    "assisted in": "Supported",
    "assisted with": "Supported",
    "involved in": "Contributed to",
    "participated in": "Contributed to",
    "tasked with": "Delivered",
    "duties included": "Delivered",
    "was in charge of": "Managed",
    "in charge of": "Managed",
    "made": "Built",
    "did": "Implemented",
    "used": "Leveraged",
}

MONTHS: frozenset[str] = frozenset(
    {
        "jan", "january", "feb", "february", "mar", "march", "apr", "april", "may",
        "jun", "june", "jul", "july", "aug", "august", "sep", "sept", "september",
        "oct", "october", "nov", "november", "dec", "december", "present", "current",
    }
)

ORG_STOPWORDS: frozenset[str] = (
    MONTHS
    | ACTION_VERBS
    | TECH_SKILLS
    | SOFT_SKILLS
    | frozenset(
        {
            "a", "an", "the", "and", "or", "of", "for", "to", "in", "on", "at", "with",
            "by", "from", "as", "is", "are", "was", "were", "be", "been", "being",
            "i", "we", "you", "they", "he", "she", "it", "my", "our", "this", "that",
            "these", "those", "summary", "experience", "skills", "education", "projects",
            "project", "work", "professional", "technical", "core", "key", "selected",
            "personal", "history", "employment", "objective", "profile", "certifications",
            "awards", "languages", "interests", "additional", "information", "bs", "ba",
            "ms", "msc", "bsc", "phd", "mba", "bachelor", "master", "university", "college",
            "institute", "school", "degree", "science", "engineering", "arts", "business",
            "york", "new", "san", "north", "south", "east", "west", "united", "states",
            "remote", "hybrid", "full", "time", "part", "intern", "internship", "senior",
            "junior", "lead", "staff", "principal", "manager", "engineer", "developer",
            "scientist", "analyst", "architect", "consultant", "director", "specialist",
            "data", "software", "machine", "learning", "product", "platform", "systems",
            "backend", "frontend", "fullstack", "web", "cloud", "devops", "ai", "ml",
            "ats", "cv", "resume", "gpa", "etc", "us", "usa", "uk", "inc", "llc", "ltd",
            "corp", "co", "company", "team", "department", "division", "group", "client",
            "clients", "stakeholders", "users", "customers", "business", "requirements",
            "results", "impact", "metrics", "performance", "quality", "scale", "issues",
            "pipelines", "models", "services", "applications", "systems", "databases",
            "reports", "dashboards", "features", "solutions", "processes", "workflows",
            "tests", "code", "scripts", "tools", "frameworks", "libraries", "environments",
        }
    )
)

# Generic job-description filler words that should never become ATS keywords.
JD_FILLER: frozenset[str] = frozenset(
    {
        "experience", "experienced", "strong", "excellent", "great", "solid", "deep",
        "proficiency", "proficient", "hands", "familiarity", "familiar", "track", "record",
        "building", "build", "designing", "design", "operating", "deploying", "deploy",
        "containerizing", "managing", "management", "understanding", "years", "year",
        "professional", "production", "environments", "environment", "team", "teams",
        "platform", "platforms", "infrastructure", "workflows", "workflow", "solutions",
        "solution", "services", "service", "systems", "system", "applications",
        "application", "business", "products", "product", "analytics", "analysis",
        "business", "skills", "skill", "ability", "knowledge", "role", "position",
        "responsibilities", "responsibility", "minimum", "preferred", "required",
        "plus", "bonus", "ideal", "candidate", "opportunity", "looking", "join",
        "drive", "driving", "deliver", "delivering", "scale", "scalable", "reliable",
        "trustworthy", "datasets", "dataset", "data", "cross", "functional", "teams",
        "mentoring", "communication", "collaboration", "hands-on",
        "manage", "use", "operate", "implement", "maintain", "develop", "create",
        "run", "optimize", "monitor", "integrate", "configure", "automate",
        "analyze", "lead", "migrate", "ensure", "strong",
        "similar", "frameworks", "framework", "technologies", "technology", "tools",
        "tool", "cloud", "code", "coding", "quality", "real", "time", "scalability",
        "stakeholder", "stakeholders", "cross-functional", "5+", "3+", "2+", "10+",
    }
)

STOPWORDS: frozenset[str] = frozenset(
    {
        "a", "about", "above", "across", "after", "again", "against", "all", "also", "am",
        "an", "and", "any", "are", "as", "at", "be", "because", "been", "before", "being",
        "below", "between", "both", "but", "by", "can", "could", "did", "do", "does",
        "doing", "down", "during", "each", "few", "for", "from", "further", "had", "has",
        "have", "having", "he", "her", "here", "hers", "herself", "him", "himself", "his",
        "how", "i", "if", "in", "into", "is", "it", "its", "itself", "just", "me", "more",
        "most", "my", "myself", "no", "nor", "not", "now", "of", "off", "on", "once",
        "only", "or", "other", "our", "ours", "ourselves", "out", "over", "own", "same",
        "she", "should", "so", "some", "such", "than", "that", "the", "their", "theirs",
        "them", "themselves", "then", "there", "these", "they", "this", "those", "through",
        "to", "too", "under", "until", "up", "very", "was", "we", "were", "what", "when",
        "where", "which", "while", "who", "whom", "why", "will", "with", "would", "you",
        "your", "yours", "yourself", "yourselves", "work", "working", "experience",
        "role", "team", "company", "using", "used", "ability", "skills", "strong",
        "excellent", "good", "great", "including", "etc", "years", "year", "new",
        "help", "helps", "responsible", "across", "within", "various", "multiple",
        "ensure", "ensuring", "support", "supported", "looking", "join", "ideal",
        "candidate", "position", "opportunity", "required", "requirements", "preferred",
        "qualifications", "about", "plus", "bonus", "must", "should", "need", "needs",
    }
)
