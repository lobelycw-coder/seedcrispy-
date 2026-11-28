import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _b(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes"}


def _f(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return default


@dataclass
class Config:
    bot_token: str = os.getenv("BOT_TOKEN", "")
    admin_ids: set[int] = field(
        default_factory=lambda: {
            int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()
        }
    )
    license_keys: set[str] = field(
        default_factory=lambda: {
            k.strip() for k in os.getenv("LICENSE_KEYS", "").split(",") if k.strip()
        }
    )

    bloom_dir: Path = Path(os.getenv("BLOOM_DIR", "./data/bloom"))
    db_path: Path = Path(os.getenv("DB_PATH", "./data/hits.sqlite3"))
    min_balance_usd: float = _f("MIN_BALANCE_USD", 0.05)

    btc_api: str = os.getenv("BTC_API", "https://blockstream.info/api").rstrip("/")
    evm_rpc: str = os.getenv("EVM_RPC", "https://eth.llamarpc.com")
    bsc_rpc: str = os.getenv("BSC_RPC", "https://bsc-dataseed.binance.org")
    polygon_rpc: str = os.getenv("POLYGON_RPC", "https://polygon-rpc.com")
    tron_api: str = os.getenv("TRON_API", "https://api.trongrid.io").rstrip("/")
    tron_key: str = os.getenv("TRON_KEY", "")
    sol_rpc: str = os.getenv("SOL_RPC", "https://api.mainnet-beta.solana.com")

    sweep_enabled: bool = _b("SWEEP_ENABLED")
    sweep_evm_key: str = os.getenv("SWEEP_EVM_KEY", "")
    sweep_min_usd: float = _f("SWEEP_MIN_USD", 1.0)
    redis_url: str = os.getenv("REDIS_URL", "")

    def ensure_dirs(self) -> None:
        self.bloom_dir.mkdir(parents=True, exist_ok=True)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)


cfg = Config()