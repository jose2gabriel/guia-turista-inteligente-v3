"""
ATIVIDADE 07 :: V3 Sistema Viajante com N8N
Centralização das dependências e mecanismos de autenticação do FastAPI.

Módulo: app.core.dependencies
Parte da atividade: 03 - Telegram ChatOps.

Responsabilidades:
    - Disponibilizar o cliente HTTP compartilhado pela aplicação.
    - Gerenciar o acesso ao registro de sessões dos usuários.
    - Identificar e validar usuários ativos por meio de sessão.
    - Autorizar operações administrativas do Telegram ChatOps.
    - Centralizar dependências reutilizáveis nos endpoints da API.

Segurança:
    - Valida sessões antes de permitir operações de usuários.
    - Exige a chave X-Support-Key para operações administrativas.
    - Rejeita acessos administrativos sem chave válida.
    - Não expõe valores de chaves ou credenciais.
"""

import secrets
from typing import Annotated, Any

import httpx
from fastapi import Depends, HTTPException, Request, Security, status
from fastapi.security import APIKeyHeader

from app.core.config import Settings, obter_settings
from app.schemas.auth import UsuarioPerfil
from app.services.sessao_service import RegistroSessoes

# auto_error=False: as mensagens e os códigos de erro continuam definidos aqui. Os esquemas
# fazem o Swagger mostrar o botão "Authorize".
esquema_usuario = APIKeyHeader(
    name="X-User-Id",
    scheme_name="Sessão do usuário",
    description="`user_id` devolvido por /api/v1/auth/google ou /api/v1/auth/visitante.",
    auto_error=False,
)
esquema_suporte = APIKeyHeader(
    name="X-Support-Key",
    scheme_name="Chave de suporte",
    description="Valor de SUPPORT_API_KEY, só para a equipe de suporte.",
    auto_error=False,
)


def erros_http(**descricoes: str) -> dict[int | str, dict[str, Any]]:
    """Documenta respostas de erro no OpenAPI: erros_http(e404="Roteiro não encontrado.")."""
    return {
        int(codigo[1:]): {
            "description": descricao,
            "content": {"application/json": {"example": {"detail": descricao}}},
        }
        for codigo, descricao in descricoes.items()
    }


ERRO_SESSAO = erros_http(e401="Sessão ausente, expirada ou inexistente.")
ERRO_SUPORTE = erros_http(e403="Acesso restrito à equipe de suporte.")


def obter_http_client(request: Request) -> httpx.AsyncClient:
    """Cliente httpx criado no lifespan: reaproveita conexões TCP/TLS (keep-alive)."""
    return request.app.state.http_client


def obter_sessoes(request: Request) -> RegistroSessoes:
    return request.app.state.sessoes


async def obter_usuario_ativo(
    sessoes: Annotated[RegistroSessoes, Depends(obter_sessoes)],
    x_user_id: Annotated[str | None, Security(esquema_usuario)],
) -> UsuarioPerfil:
    """Usuário identificado pelo header X-User-Id. 401 se ausente, desconhecido ou expirado."""
    if not x_user_id:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, detail="Entre com o Google ou como visitante."
        )
    perfil = await sessoes.obter(x_user_id)
    if perfil is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, detail="Sessão expirada ou inexistente. Entre novamente."
        )
    return perfil


async def obter_suporte_autorizado(
    config: Annotated[Settings, Depends(obter_settings)],
    x_support_key: Annotated[str | None, Security(esquema_suporte)],
) -> None:
    """Autoriza operações administrativas mediante X-Support-Key."""
    # compare_digest leva o mesmo tempo acertando ou errando: não revela a chave aos poucos.
    if not config.support_api_key or not secrets.compare_digest(
        (x_support_key or "").encode(), config.support_api_key.encode()
    ):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="Acesso restrito à equipe de suporte.",
        )


HttpClient = Annotated[httpx.AsyncClient, Depends(obter_http_client)]
Sessoes = Annotated[RegistroSessoes, Depends(obter_sessoes)]
UsuarioAtivo = Annotated[UsuarioPerfil, Depends(obter_usuario_ativo)]
Config = Annotated[Settings, Depends(obter_settings)]
SuporteAutorizado = Annotated[None, Depends(obter_suporte_autorizado)]
