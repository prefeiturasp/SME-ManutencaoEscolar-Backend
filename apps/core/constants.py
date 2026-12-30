"""Constantes e escolhas compartilhadas pela aplicação Core.

Centraliza endpoints de integração, configurações padrão, extensões de
arquivos suportadas, limites de tamanho e escolhas utilizadas pelos modelos.
"""

from django.db import models

ENDPOINT_AUTENTICACAO = "/v1/autenticacao"
ENDPOINT_USUARIO_EXISTE_CORESSO = "/AutenticacaoSgp/UsuarioExisteCoreSSO"
ENDPOINT_ALTERAR_SENHA_CORESSO = "/AutenticacaoSgp/AlterarSenha"
ENDPOINT_DADOS_PARA_COMAPRE = "/AutenticacaoCOMAPRE/{registro_funcional}/dados"
EOL_SERVICE_NAME = "sme-api-eol"

TIMEOUT_DEFAULT = 30

EXTENSOES_IMAGENS = ["jpg", "jpeg", "png", "webp"]
EXTENSOES_DOCUMENTOS = ["pdf", "xlsx"]

TAMANHO_MAXIMO_ARQUIVO = 2 * 1024 * 1024


class EstadoChoices(models.TextChoices):
    """Define as unidades federativas brasileiras.

    Os valores armazenados correspondem às siglas oficiais dos estados
    e do Distrito Federal, enquanto os rótulos representam seus nomes
    por extenso.
    """

    AC = "AC", "Acre"
    AL = "AL", "Alagoas"
    AP = "AP", "Amapá"
    AM = "AM", "Amazonas"
    BA = "BA", "Bahia"
    CE = "CE", "Ceará"
    DF = "DF", "Distrito Federal"
    ES = "ES", "Espírito Santo"
    GO = "GO", "Goiás"
    MA = "MA", "Maranhão"
    MT = "MT", "Mato Grosso"
    MS = "MS", "Mato Grosso do Sul"
    MG = "MG", "Minas Gerais"
    PA = "PA", "Pará"
    PB = "PB", "Paraíba"
    PR = "PR", "Paraná"
    PE = "PE", "Pernambuco"
    PI = "PI", "Piauí"
    RJ = "RJ", "Rio de Janeiro"
    RN = "RN", "Rio Grande do Norte"
    RS = "RS", "Rio Grande do Sul"
    RO = "RO", "Rondônia"
    RR = "RR", "Roraima"
    SC = "SC", "Santa Catarina"
    SP = "SP", "São Paulo"
    SE = "SE", "Sergipe"
    TO = "TO", "Tocantins"


class TipoArquivo(models.TextChoices):
    """Define os tipos de arquivo suportados pela aplicação."""

    IMAGEM = "imagem", "Imagem"
    DOCUMENTO = "documento", "Documento"
    COMPACTADO = "compactado", "Compactado"


MAPA_EXTENSOES_TIPO_ARQUIVO = {
    **dict.fromkeys(EXTENSOES_IMAGENS, TipoArquivo.IMAGEM),
    **dict.fromkeys(EXTENSOES_DOCUMENTOS, TipoArquivo.DOCUMENTO),
}
