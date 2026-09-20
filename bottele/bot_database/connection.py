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

_client: AsyncIOMotorClient | None = None

def get_client() -> AsyncIOMotorClient:
    global _client
    if _client is None:
        client_kwargs = {
            "serverSelectionTimeoutMS": 10000,
            "connectTimeoutMS": 20000,
            "socketTimeoutMS": 20000,
            "maxIdleTimeMS": 45000,
            "retryWrites": True,
        }
        if ca_file and "mongodb+srv" in MONGO_URI.lower():
            client_kwargs["tlsCAFile"] = ca_file
        _client = AsyncIOMotorClient(MONGO_URI, **client_kwargs)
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
