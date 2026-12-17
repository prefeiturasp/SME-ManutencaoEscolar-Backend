from datetime import timedelta
from unittest.mock import Mock, patch

import pytest
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.db.models import ObjectDoesNotExist
from django.utils import timezone

from apps.escola.models import (
    DiretoriaRegional,
    Unidadeeducacional,
)
from apps.usuarios.constants import PerfilAcesso
from apps.usuarios.exceptions import UsuarioNaoEncontradoError
from apps.usuarios.models import CargoEOL, HistoricoAcessoUsuario, Usuario
from apps.usuarios.repository.usuario_repository import UsuarioRepository

pytestmark = pytest.mark.django_db


def _criar_usuario_sme(**campos: object) -> Usuario:
    perfil = campos.pop("perfil_acesso", PerfilAcesso.SME)

    dados: dict[str, object] = {
        "username": campos.pop("username"),
        "nome": campos.pop("nome", "Usuário SME"),
        "email": campos.pop("email", "usuario@sme.com"),
    }
    dados.update(campos)

    usuario = Usuario.objects.create(**dados)

    HistoricoAcessoUsuario.objects.create(
        usuario=usuario,
        perfil=perfil,
    )

    return usuario


class TestUsuarioRepository:
    def test_atualizar_ou_criar_novo_usuario_rf(self):
        """Verifica atualizar ou criar novo usuario rf."""
        resultado = UsuarioRepository.atualizar_ou_criar(
            dados_usuario={
                "nome": "João",
                "email": "joao@email.com",
                "codigo_rf": "1234567",
                "cpf": None,
            },
        )

        usuario = Usuario.objects.get(registro_funcional="1234567")

        assert resultado["id"] == usuario.id
        assert usuario.nome == "João"
        assert usuario.email == "joao@email.com"

    def test_atualizar_ou_criar_utiliza_cpf_quando_rf_invalido(self):
        """Verifica atualizar ou criar utiliza cpf quando rf invalido."""
        resultado = UsuarioRepository.atualizar_ou_criar(
            dados_usuario={
                "nome": "João",
                "email": "joao@email.com",
                "codigo_rf": None,
                "cpf": "12345678901",
            },
        )

        usuario = Usuario.objects.get(cpf="12345678901")

        assert resultado["id"] == usuario.id
        assert usuario.cargo is None

    def test_atualizar_ou_criar_atualiza_usuario_existente(
        self,
        usuario_ativo,
    ):
        """Verifica atualizar ou criar atualiza usuario existente."""
        usuario_ativo.registro_funcional = "1234567"
        usuario_ativo.username = "1234567"
        usuario_ativo.email = "antigo@email.com"
        usuario_ativo.nome = "Nome Antigo"
        usuario_ativo.save()

        resultado = UsuarioRepository.atualizar_ou_criar(
            dados_usuario={
                "nome": "Nome Novo",
                "email": "novo@email.com",
                "codigo_rf": usuario_ativo.registro_funcional,
                "cpf": None,
            }
        )

        usuario_ativo.refresh_from_db()

        assert resultado["id"] == usuario_ativo.id
        assert usuario_ativo.nome == "Nome Novo"
        assert usuario_ativo.email == "novo@email.com"

    def test_atualizar_ou_criar_sem_rf_e_sem_cpf(self):
        """Verifica atualizar ou criar sem rf e sem cpf."""
        with pytest.raises(
            ValueError,
            match="É necessário fornecer registro_funcional ou cpf",
        ):
            UsuarioRepository.atualizar_ou_criar(
                dados_usuario={
                    "nome": "João",
                    "email": "joao@email.com",
                    "codigo_rf": None,
                    "cpf": None,
                },
            )

    def test_usuario_existe_por_id_retorna_true_para_usuario_ativo(
        self,
        usuario_ativo,
    ):
        """Verifica se existe por id retorna true para usuario ativo."""
        assert UsuarioRepository.usuario_existe_por_id(usuario_ativo.id)

    def test_usuario_existe_por_id_retorna_false_para_usuario_inativo(
        self,
        usuario_inativo,
    ):
        """Verifica se existe por id retorna false para usuario inativo."""
        assert not UsuarioRepository.usuario_existe_por_id(usuario_inativo.id)

    def test_usuario_existe_por_id_retorna_false_para_id_inexistente(self):
        """Verifica se existe por id retorna false para id inexistente."""
        assert not UsuarioRepository.usuario_existe_por_id(99999)

    def test_retorna_username_usuario(
        self,
        usuario_ativo,
    ):
        """Verifica se retorna username usuario."""
        resultado = UsuarioRepository.retorna_username_usuario(
            usuario_ativo.id
        )

        assert resultado == {
            "username": usuario_ativo.username,
        }

    def test_retorna_username_usuario_lanca_excecao_quando_usuario_nao_existe(
        self,
    ):
        """Verifica se lanca excecao quando usuario nao existe."""
        with pytest.raises(UsuarioNaoEncontradoError) as exc:
            UsuarioRepository.retorna_username_usuario(99999)

        assert exc.value.title == "Usuário não encontrado."
        assert (
            exc.value.detail
            == "Não foi encontrado um usuário ativo com o identificador "
            "informado."
        )

    def test_retorna_username_usuario_lanca_excecao_quando_usuario_inativo(
        self,
        usuario_inativo,
    ):
        """Verifica se lanca excecao quando usuario inativo."""
        with pytest.raises(UsuarioNaoEncontradoError):
            UsuarioRepository.retorna_username_usuario(usuario_inativo.id)

    def test_deve_retornar_usuario(
        self,
        usuario_ativo,
    ):
        """Verifica deve retornar usuario."""
        resultado = UsuarioRepository._consulta_por_username(
            usuario_ativo.username
        )

        assert resultado == usuario_ativo

    def test_deve_lancar_exception_quando_usuario_nao_existir(self):
        """Verifica se deve lancar exception quando usuario nao existir."""
        with pytest.raises(ObjectDoesNotExist):
            UsuarioRepository._consulta_por_username("usuario-inexistente")

    def test_deve_retornar_dicionario(self, usuario_ativo, usuario_ativo_dict):
        """Verifica se deve retornar dicionario."""
        resultado = UsuarioRepository._retorna_usuario_em_dicionario(
            usuario_ativo
        )

        assert resultado == usuario_ativo_dict

    @patch.object(
        UsuarioRepository,
        "_retorna_usuario_em_dicionario",
    )
    @patch.object(
        UsuarioRepository,
        "_consulta_por_username",
    )
    def test_deve_retornar_usuario_em_dicionario(
        self, consulta_mock, retorna_mock, usuario_ativo, usuario_ativo_dict
    ):
        """Verifica se deve retornar usuario em dicionario."""
        consulta_mock.return_value = usuario_ativo
        retorna_mock.return_value = usuario_ativo_dict

        resultado = UsuarioRepository.busca_usuario_por_username(
            usuario_ativo.username
        )

        assert resultado == usuario_ativo_dict

        consulta_mock.assert_called_once_with(usuario_ativo.username)
        retorna_mock.assert_called_once_with(usuario_ativo)

    @patch.object(
        UsuarioRepository,
        "_consulta_por_username",
    )
    def test_deve_lancar_exception(
        self,
        consulta_mock,
    ):
        """Verifica se deve lancar exception."""
        consulta_mock.side_effect = ObjectDoesNotExist

        with pytest.raises(ObjectDoesNotExist):
            UsuarioRepository.busca_usuario_por_username("123")

    def test_atualizar_senha_usuario_invalida_token(self, usuario_ativo):
        """Deve invalidar o token após alterar a senha."""
        token_generator = PasswordResetTokenGenerator()

        token = token_generator.make_token(usuario_ativo)
        assert token_generator.check_token(usuario_ativo, token)

        UsuarioRepository.atualizar_senha_usuario(
            usuario_ativo.username,
            "nova-senha-123",
        )

        usuario_ativo.refresh_from_db()

        assert not token_generator.check_token(usuario_ativo, token)

    def test_listar_usuarios_ue_retorna_apenas_usuarios_da_unidade(
        self,
        unidade_educacional_emef: Unidadeeducacional,
        diretoria_regional_centro: DiretoriaRegional,
    ) -> None:
        """Lista usuários UE ativos, com e-mail, vinculados à unidade."""
        outra_unidade = Unidadeeducacional.objects.create(
            codigo_eol="100002",
            nome="EMEF OUTRA",
            diretoria_regional=diretoria_regional_centro,
            tipo_escola=unidade_educacional_emef.tipo_escola,
            subprefeitura=unidade_educacional_emef.subprefeitura,
            status=True,
        )

        def _criar_usuario(
            username: str,
            unidade: Unidadeeducacional | None = None,
            perfil: str = PerfilAcesso.UE,
            **campos: object,
        ) -> None:
            dados: dict[str, object] = {
                "username": username,
                "nome": f"Usuário {username}",
                "email": f"{username}@teste.com",
            }
            dados.update(campos)
            usuario = Usuario.objects.create(**dados)

            if unidade is not None:
                HistoricoAcessoUsuario.objects.create(
                    usuario=usuario,
                    perfil=perfil,
                    unidade_educacional=unidade,
                )

        unidade = unidade_educacional_emef
        _criar_usuario("1000021", unidade)
        _criar_usuario("1000020", unidade)
        _criar_usuario("1000022", unidade, is_active=False)
        _criar_usuario("1000023", unidade, email=" ")
        _criar_usuario("1000025", outra_unidade)
        _criar_usuario("1000027")
        usuario_dre = Usuario.objects.create(
            username="1000026",
            nome="Usuário 1000026",
            email="1000026@teste.com",
        )

        HistoricoAcessoUsuario.objects.create(
            usuario=usuario_dre,
            perfil=PerfilAcesso.DRE,
            diretoria_regional=diretoria_regional_centro,
        )
        usuario_encerrado = Usuario.objects.create(
            username="1000024",
            nome="Usuário 1000024",
            email="1000024@teste.com",
        )

        HistoricoAcessoUsuario.objects.create(
            usuario=usuario_encerrado,
            perfil=PerfilAcesso.UE,
            unidade_educacional=unidade,
            data_inicio=timezone.now() - timezone.timedelta(days=1),
            data_fim=timezone.now(),
        )

        usuarios = UsuarioRepository.listar_usuarios_ue(unidade.id)

        assert usuarios == [
            {
                "nome": "Usuário 1000020",
                "email": "1000020@teste.com",
                "username": "1000020",
            },
            {
                "nome": "Usuário 1000021",
                "email": "1000021@teste.com",
                "username": "1000021",
            },
        ]

    def test_listar_ids_usuarios_ue_nao_exige_email(
        self,
        unidade_educacional_emef: Unidadeeducacional,
        diretoria_regional_centro: DiretoriaRegional,
    ) -> None:
        """Lista os IDs dos usuários UE ativos vinculados à unidade."""
        outra_unidade = Unidadeeducacional.objects.create(
            codigo_eol="100002",
            nome="EMEF OUTRA",
            diretoria_regional=diretoria_regional_centro,
            tipo_escola=unidade_educacional_emef.tipo_escola,
            subprefeitura=unidade_educacional_emef.subprefeitura,
            status=True,
        )
        cenarios = [
            ("1000031", unidade_educacional_emef, True, True, ""),
            ("1000032", unidade_educacional_emef, True, False, "a@b.com"),
            ("1000033", unidade_educacional_emef, False, True, "a@b.com"),
            ("1000034", outra_unidade, True, True, "a@b.com"),
        ]

        usuarios = {}
        for username, unidade, acesso_ativo, usuario_ativo, email in cenarios:
            usuario = Usuario.objects.create(
                username=username,
                nome=username,
                email=email,
                is_active=usuario_ativo,
            )
            usuarios[username] = usuario

            if acesso_ativo:
                HistoricoAcessoUsuario.objects.create(
                    usuario=usuario,
                    perfil=PerfilAcesso.UE,
                    unidade_educacional=unidade,
                )
            else:
                agora = timezone.now()
                HistoricoAcessoUsuario.objects.create(
                    usuario=usuario,
                    perfil=PerfilAcesso.UE,
                    unidade_educacional=unidade,
                    data_inicio=agora - timedelta(days=1),
                    data_fim=agora,
                )

        ids = UsuarioRepository.listar_ids_usuarios_ue(
            unidade_educacional_emef.id
        )

        assert ids == [usuarios["1000031"].id]

    def test_listar_ids_usuarios_gme_sme_nao_exige_email(
        self,
        cargo_perfil_sme: CargoEOL,
        cargo_perfil_diretor: CargoEOL,
    ) -> None:
        """Lista os IDs dos usuários GME/SME ativos, com ou sem e-mail."""
        sem_email = _criar_usuario_sme(
            username="3100001", cargo=cargo_perfil_sme, email=""
        )
        com_email = _criar_usuario_sme(
            username="3100002", cargo=cargo_perfil_sme, email="a@sme.com"
        )
        _criar_usuario_sme(
            username="3100003", cargo=cargo_perfil_sme, is_active=False
        )
        Usuario.objects.create(
            username="3100004",
            nome="Usuário DRE",
            cargo=cargo_perfil_diretor,
        )

        ids = UsuarioRepository.listar_ids_usuarios_gme_sme()

        assert sorted(ids) == sorted([sem_email.id, com_email.id])

    def test_listar_usuarios_gme_sme_retorna_apenas_ativos_com_email(
        self,
        cargo_perfil_sme: CargoEOL,
        cargo_perfil_diretor: CargoEOL,
    ) -> None:
        """Lista usuários GME/SME ativos e com e-mail, ordenados por nome."""
        cenarios: list[tuple[str, dict[str, object]]] = [
            ("3000002", {"nome": "Bruna GME"}),
            ("3000001", {"nome": "Alice GME"}),
            ("3000003", {"is_active": False}),
            ("3000004", {"email": " "}),
        ]
        for username, campos in cenarios:
            dados: dict[str, object] = {
                "username": username,
                "registro_funcional": username,
                "nome": f"Usuário {username}",
                "email": f"{username}@sme.com",
                "cargo": cargo_perfil_sme,
            }
            dados.update(campos)
            _criar_usuario_sme(**dados)
        Usuario.objects.create(
            username="3000005",
            registro_funcional="3000005",
            nome="Usuário DRE",
            email="3000005@sme.com",
            cargo=cargo_perfil_diretor,
        )

        usuarios = UsuarioRepository.listar_usuarios_gme_sme()

        assert usuarios == [
            {
                "nome": "Alice GME",
                "email": "3000001@sme.com",
                "registro_funcional": "3000001",
            },
            {
                "nome": "Bruna GME",
                "email": "3000002@sme.com",
                "registro_funcional": "3000002",
            },
        ]

    def test_atualizar_ou_criar_registra_falha_inesperada(self):
        """Registra e propaga erros inesperados na sincronização do usuário."""
        erro = RuntimeError("falha na persistência")
        manager = Mock()
        manager.get_or_create.side_effect = erro

        with (
            patch(
                "apps.usuarios.repository.usuario_repository.Usuario.objects",
                manager,
            ),
            patch(
                "apps.usuarios.repository.usuario_repository.logger"
            ) as logger_mock,
            pytest.raises(RuntimeError, match="falha na persistência"),
        ):
            UsuarioRepository.atualizar_ou_criar(
                {
                    "nome": "João",
                    "email": "joao@email.com",
                    "codigo_rf": "1234567",
                    "cpf": None,
                }
            )

        logger_mock.exception.assert_called_once_with(
            "Erro ao criar ou atualizar usuário durante a sincronização."
        )

    def test_atualizar_senha_registra_falha_inesperada(self, monkeypatch):
        """Registra e propaga erros inesperados ao salvar a nova senha."""
        erro = RuntimeError("falha ao atualizar senha")
        usuario = Mock()
        usuario.save.side_effect = erro
        logger_mock = Mock()
        monkeypatch.setattr(
            "apps.usuarios.repository.usuario_repository.logger", logger_mock
        )
        monkeypatch.setattr(
            UsuarioRepository,
            "_consulta_por_username",
            Mock(return_value=usuario),
        )

        with pytest.raises(RuntimeError, match="falha ao atualizar senha"):
            UsuarioRepository.atualizar_senha_usuario("1234567", "nova-senha")

        logger_mock.exception.assert_called_once_with(
            "Erro ao atualizar a senha do usuário."
        )

    def test_atualizar_senha_usuario_propaga_usuario_nao_encontrado(
        self, monkeypatch
    ):
        """Propaga erro ao tentar atualizar usuário inexistente."""
        erro = ObjectDoesNotExist("Usuário não encontrado.")
        consulta_mock = Mock(side_effect=erro)
        monkeypatch.setattr(
            UsuarioRepository,
            "_consulta_por_username",
            consulta_mock,
        )

        with pytest.raises(ObjectDoesNotExist, match="Usuário não encontrado"):
            UsuarioRepository.atualizar_senha_usuario("1234567", "nova-senha")

        consulta_mock.assert_called_once_with("1234567")

    def test_deve_retornar_perfil_mesmo_sem_cargo(self):
        """Verifica deve retornar perfil mesmo sem cargo."""
        usuario = Usuario.objects.create(
            username="usuario-sem-cargo",
            nome="Usuário sem cargo",
            email="usuario@email.com",
        )

        HistoricoAcessoUsuario.objects.create(
            usuario=usuario,
            perfil=PerfilAcesso.SME,
        )

        resultado = UsuarioRepository._retorna_usuario_em_dicionario(usuario)

        assert resultado["perfil_acesso"] == {
            "cargo": None,
            "perfil": {
                "codigo": PerfilAcesso.SME,
                "descricao": PerfilAcesso(PerfilAcesso.SME).label,
            },
        }

    def test_obter_diretoria_regional_retorna_none_sem_acesso(
        self,
        monkeypatch,
    ):
        """Verifica obter diretoria regional retorna none sem acesso."""
        monkeypatch.setattr(
            UsuarioRepository,
            "obter_acesso_ativo",
            Mock(return_value=None),
        )

        resultado = UsuarioRepository.obter_diretoria_regional("1234567")

        assert resultado is None

    def test_obter_diretoria_regional_serializa_diretoria(
        self,
        monkeypatch,
    ):
        """Verifica obter diretoria regional serializa diretoria."""
        diretoria = Mock()
        acesso = Mock()
        acesso.diretoria_regional = diretoria

        monkeypatch.setattr(
            UsuarioRepository,
            "obter_acesso_ativo",
            Mock(return_value=acesso),
        )

        serializado = {"id": 10, "nome": "DRE Teste"}
        serializar_mock = Mock(return_value=serializado)

        monkeypatch.setattr(
            "apps.usuarios.repository.usuario_repository."
            "DiretoriaRegionalRepository.serializar",
            serializar_mock,
        )

        resultado = UsuarioRepository.obter_diretoria_regional("1234567")

        assert resultado == serializado
        serializar_mock.assert_called_once_with(diretoria)
