from dataclasses import dataclass, field
import os
from pathlib import Path
from typing import List, Optional
from urllib.parse import urlparse, urlunparse
from dotenv import load_dotenv
from .constants import (
    ASPECT_RATIOS,
    MODEL_NANO_BANANA_3,
    SUPPORTED_MODELS,
)


def _split_csv(value: str) -> List[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _inject_proxy_token(gateway_url: str, agent_token: Optional[str]) -> str:
    """Attach OneCLI agent token as proxy basic-auth if not already present in URL."""
    if not agent_token or not gateway_url:
        return gateway_url
    parsed = urlparse(gateway_url)
    if parsed.username or parsed.password:
        return gateway_url
    netloc = f"onecli:{agent_token}@{parsed.netloc}"
    return urlunparse(parsed._replace(netloc=netloc))


@dataclass
class ServerConfig:
    """Server configuration settings for local stdio and remote Streamable HTTP MCP."""

    gemini_api_key: str
    server_name: str = "nanobanana-mcp-server"
    transport: str = "stdio"  # stdio, http, or streamable-http
    host: str = "127.0.0.1"
    port: int = 9000
    mask_error_details: bool = False
    max_concurrent_requests: int = 10
    image_output_dir: str = ""

    # OneCLI credential gateway settings (injects real Gemini key at network layer)
    onecli_enabled: bool = False
    onecli_gateway_url: str = ""
    onecli_agent_token: Optional[str] = None
    onecli_ca_cert: Optional[str] = None

    # Remote MCP (Streamable HTTP) settings
    stateless_http: bool = True
    host_origin_protection: str = "false"  # "false" behind Cloudflare Worker/Tunnel, or "auto"/"true"
    allowed_hosts: List[str] = field(default_factory=list)
    allowed_origins: List[str] = field(default_factory=list)

    # Edge / origin auth settings
    # Default "none": Cloudflare Worker / Cloudflare Access handles OAuth + DCR at edge
    auth_mode: str = "none"  # "none" or "bearer"
    bearer_token: Optional[str] = None

    # Public URLs & standalone /ul + /dl endpoints
    public_base_url: str = ""
    upload_token: str = ""
    download_token: str = ""

    # Optional Asset Intelligence integration (disabled unless configured)
    asset_catalog_url: str = ""

    @property
    def output_dir(self) -> str:
        """Backward-compatible alias for image_output_dir."""
        return self.image_output_dir

    @property
    def effective_onecli_proxy_url(self) -> Optional[str]:
        """Return OneCLI proxy URL with optional agent token embedded."""
        if not self.onecli_enabled and not self.onecli_gateway_url:
            return None
        base = self.onecli_gateway_url or "http://127.0.0.1:10255"
        return _inject_proxy_token(base, self.onecli_agent_token)

    @classmethod
    def from_env(cls) -> "ServerConfig":
        """Load configuration from environment variables."""
        load_dotenv(override=True)

        onecli_gateway_url = (
            os.getenv("ONECLI_GATEWAY_URL", "").strip()
            or os.getenv("HTTPS_PROXY", "").strip()
            or os.getenv("https_proxy", "").strip()
        )
        onecli_agent_token = os.getenv("ONECLI_AGENT_TOKEN", "").strip() or None
        onecli_ca_cert = (
            os.getenv("ONECLI_CA_CERT", "").strip()
            or os.getenv("SSL_CERT_FILE", "").strip()
            or None
        )
        onecli_flag = os.getenv("ONECLI_ENABLED", "").strip().lower()
        if onecli_flag in ("true", "1", "yes"):
            onecli_enabled = True
        elif onecli_flag in ("false", "0", "no"):
            onecli_enabled = False
        else:
            onecli_enabled = bool(onecli_gateway_url or onecli_agent_token)

        if onecli_enabled and not onecli_gateway_url:
            onecli_gateway_url = "http://127.0.0.1:10255"

        # Prefer GEMINI_API_KEY strictly; fall back to OneCLI placeholder when OneCLI is enabled
        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not api_key:
            if onecli_enabled:
                api_key = os.getenv("ONECLI_PLACEHOLDER_KEY", "onecli-managed")
            else:
                raise ValueError(
                    "GEMINI_API_KEY or GOOGLE_API_KEY must be set (or set ONECLI_ENABLED=true)"
                )

        # Handle image output directory
        output_dir = os.getenv("IMAGE_OUTPUT_DIR", "").strip()
        if not output_dir:
            output_dir = str(Path.home() / "nanobanana-images")

        output_path = Path(output_dir).expanduser().resolve()
        output_path.mkdir(parents=True, exist_ok=True)

        public_base_url = (
            os.getenv("PUBLIC_BASE_URL", "").strip()
            or os.getenv("CATALOG_BASE_URL", "").strip()
        ).rstrip("/")

        asset_catalog_url = (
            os.getenv("ASSET_CATALOG_URL", "").strip()
            or os.getenv("ASSET_INTELLIGENCE_API_URL", "").strip()
        )

        auth_mode = os.getenv("MCP_AUTH_MODE", "none").strip().lower()
        if auth_mode not in ("none", "bearer"):
            auth_mode = "none"

        return cls(
            gemini_api_key=api_key,
            server_name=os.getenv("MCP_SERVER_NAME", "nanobanana-mcp-server"),
            transport=os.getenv("FASTMCP_TRANSPORT", "stdio").strip().lower(),
            host=os.getenv("FASTMCP_HOST", "127.0.0.1"),
            port=int(os.getenv("FASTMCP_PORT", "9000")),
            mask_error_details=os.getenv("FASTMCP_MASK_ERRORS", "false").lower() == "true",
            image_output_dir=str(output_path),
            onecli_enabled=onecli_enabled,
            onecli_gateway_url=onecli_gateway_url,
            onecli_agent_token=onecli_agent_token,
            onecli_ca_cert=onecli_ca_cert,
            stateless_http=os.getenv("FASTMCP_STATELESS_HTTP", "true").lower() != "false",
            host_origin_protection=os.getenv("FASTMCP_HOST_ORIGIN_PROTECTION", "false").strip().lower(),
            allowed_hosts=_split_csv(os.getenv("FASTMCP_ALLOWED_HOSTS", "")),
            allowed_origins=_split_csv(os.getenv("FASTMCP_ALLOWED_ORIGINS", "")),
            auth_mode=auth_mode,
            bearer_token=os.getenv("MCP_BEARER_TOKEN", "").strip() or None,
            public_base_url=public_base_url,
            upload_token=os.getenv("UPLOAD_TOKEN", "").strip(),
            download_token=os.getenv("DOWNLOAD_TOKEN", "").strip()
            or os.getenv("CATALOG_DOWNLOAD_TOKEN", "").strip(),
            asset_catalog_url=asset_catalog_url,
        )


@dataclass
class GeminiConfig:
    """Gemini API specific configuration.

    Defaults to Gemini Nano Banana 3 (gemini-nano-banana-3) with support for:
    - Native alpha transparency (background="transparent")
    - Layer decomposition & object segmentation
    - Layered SVG generation (task="SVG_LAYERING")
    - Direct upscaling up to 8K (task="UPSCALE")
    - Hard mask-based editing (ImageMetadata BASE_IMAGE / MASK)
    - Stateful multi-turn editing (Interactions API previous_interaction_id)
    - Dense visual perception (depth, 3D normals, instance segmentation)
    - Google Web + Image Search grounding
    """

    model_name: str = field(
        default_factory=lambda: os.getenv("GEMINI_IMAGE_MODEL", MODEL_NANO_BANANA_3).strip()
        or MODEL_NANO_BANANA_3
    )
    api_version: str = field(
        default_factory=lambda: os.getenv("GEMINI_API_VERSION", "v1beta").strip() or "v1beta"
    )
    use_vertexai: bool = field(
        default_factory=lambda: os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "false").lower() == "true"
    )
    location: str = field(
        default_factory=lambda: os.getenv("GOOGLE_CLOUD_LOCATION", "global").strip() or "global"
    )

    supported_models: tuple = SUPPORTED_MODELS
    max_images_per_request: int = 14

    # Image configuration
    max_inline_image_size: int = 25 * 1024 * 1024  # 25MB
    default_image_format: str = "png"
    default_resolution: str = "2K"  # Options: "0.5K", "1K", "2K", "4K", "8K"
    supported_resolutions: tuple = ("0.5K", "1K", "2K", "4K", "8K")
    supported_backgrounds: tuple = ("auto", "opaque", "transparent")
    supported_tasks: tuple = ("UPSCALE", "SVG_LAYERING")
    supported_thinking_levels: tuple = ("minimal", "low", "medium", "high")

    request_timeout: int = 180  # seconds - allows 4K/8K & multi-layer decomposition
    supported_aspect_ratios: tuple = tuple(ASPECT_RATIOS)
    enable_grounding: bool = False
