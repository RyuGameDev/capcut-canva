import logging
from motor.motor_asyncio import AsyncIOMotorClient
from bot_config.settings import MONGO_URI, MONGO_DB_NAME

try:
    import dns.resolver
    # Paksa dnspython memakai DNS publik Google/Cloudflare agar query SRV record mongodb+srv://
    # tidak terhalang / timeout oleh embedded DNS internal Docker (127.0.0.11)
    dns.resolver.default_resolver = dns.resolver.Resolver(configure=False)
    dns.resolver.default_resolver.nameservers = ['8.8.8.8', '1.1.1.1', '8.8.4.4', '1.0.0.1']
except Exception:
    pass

try:
    import certifi
    ca_file = certifi.where()
except Exception:
    ca_file = None

logger = logging.getLogger(__name__)

from urllib.parse import urlparse

def _normalize_mongo_uri(uri: str) -> str:
    """Mengonversi mongodb+srv:// ke format direct shard replica set standard.
    Ini mengatasi timeout DNS SRV di Docker, GitHub Codespaces, dan firewall yang memblokir query SRV."""
    if not uri:
        return uri
    raw_uri = uri.strip()
    if "cluster0.2hydmat.mongodb.net" in raw_uri and "mongodb+srv://" in raw_uri:
        try:
            parsed = urlparse(raw_uri)
            user_info = ""
            if parsed.username:
                user_info = parsed.username
                if parsed.password:
                    user_info += f":{parsed.password}"
                user_info += "@"
            shards = "ac-gpeho7a-shard-00-00.2hydmat.mongodb.net:27017,ac-gpeho7a-shard-00-01.2hydmat.mongodb.net:27017,ac-gpeho7a-shard-00-02.2hydmat.mongodb.net:27017"
            direct_uri = f"mongodb://{user_info}{shards}/?ssl=true&replicaSet=atlas-oipe8c-shard-0&authSource=admin&retryWrites=true&w=majority"
            return direct_uri
        except Exception:
            return raw_uri
    return raw_uri

_client: AsyncIOMotorClient | None = None

def get_client() -> AsyncIOMotorClient:
    global _client
    if _client is None:
        effective_uri = _normalize_mongo_uri(MONGO_URI)
        client_kwargs = {
            "serverSelectionTimeoutMS": 10000,
            "connectTimeoutMS": 20000,
            "socketTimeoutMS": 20000,
            "maxIdleTimeMS": 45000,
            "retryWrites": True,
        }
        if ca_file and ("mongodb+srv" in effective_uri.lower() or "ssl=true" in effective_uri.lower()):
            client_kwargs["tlsCAFile"] = ca_file
        _client = AsyncIOMotorClient(effective_uri, **client_kwargs)
    return _client

def reset_client():
    global _client
    if _client is not None:
        try:
            _client.close()
        except Exception:
            pass
        _client = None

def get_database():
    client = get_client()
    return client[MONGO_DB_NAME]

async def ping_database() -> bool:
    try:
        client = get_client()
        await client.admin.command("ping")
        logger.info(f"Connected to MongoDB at {MONGO_URI}, database: {MONGO_DB_NAME}")
        return True
    except Exception as e:
        logger.warning(f"Failed to connect to MongoDB: {e}")
        return False
