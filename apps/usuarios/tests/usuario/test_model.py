from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.usuarios.constants import PerfilAcesso
from apps.usuarios.models import CargoEOL, HistoricoAcessoUsuario, Usuario


@pytest.mark.django_db
class TestUsuarioModel:
    def test_str_retorna_nome_usuario(self):
        """Retorna o nome do usuário ao converter a instância para string."""
        cargo = CargoEOL.objects.create(
            codigo="9999",
            nome="Diretor",
            perfil=PerfilAcesso.UE,
        )

        usuario = Usuario.objects.create(
            username="1234567",
            nome="João da Silva",
            registro_funcional="1234567",
            cpf="12345678901",
            cargo=cargo,
        )

        assert str(usuario) == "João da Silva"

    def test_str_retorna_usuario_sem_perfil(self):
        """Retorna None quando o usuário não possui perfil de acesso ativo."""
        usuario = Usuario.objects.create(
            username="1234567",
            nome="João da Silva",
            registro_funcional="1234567",
            cpf="12345678901",
        )

        assert usuario.perfil is None

    @pytest.mark.parametrize(
        ("perfil", "vinculos"),
        [
            (
                PerfilAcesso.UE,
                {"unidade_educacional_id": 1},
            ),
            (
                PerfilAcesso.DRE,
                {"diretoria_regional_id": 1},
            ),
            (
                PerfilAcesso.EMPRESA,
                {"empresa_id": 1},
            ),
            (PerfilAcesso.SME, {}),
        ],
    )
    def test_clean_aceita_perfil_com_vinculo_correto(self, perfil, vinculos):
        """Aceita perfis quando os vínculos informados são compatíveis."""
        historico = HistoricoAcessoUsuario(perfil=perfil, **vinculos)

        historico.clean()

    @pytest.mark.parametrize(
        ("perfil", "campo"),
        [
            (PerfilAcesso.UE, "unidade_educacional"),
            (PerfilAcesso.DRE, "diretoria_regional"),
            (PerfilAcesso.EMPRESA, "empresa"),
        ],
    )
    def test_clean_exige_vinculo_do_perfil(self, perfil, campo):
        """Rejeita perfis que não possuem o vínculo obrigatório."""
        historico = HistoricoAcessoUsuario(perfil=perfil)

        with pytest.raises(ValidationError) as exc:
            historico.clean()

        assert campo in exc.value.message_dict

    @pytest.mark.parametrize(
        ("perfil", "vinculo_proibido"),
        [
            (PerfilAcesso.UE, {"diretoria_regional_id": 1}),
            (PerfilAcesso.DRE, {"empresa_id": 1}),
            (PerfilAcesso.EMPRESA, {"unidade_educacional_id": 1}),
            (PerfilAcesso.SME, {"unidade_educacional_id": 1}),
        ],
    )
    def test_clean_rejeita_vinculo_nao_permitido(
        self, perfil, vinculo_proibido
    ):
        """Rejeita vínculos incompatíveis com o perfil informado."""
        historico = HistoricoAcessoUsuario(
            perfil=perfil,
            **vinculo_proibido,
        )

        with pytest.raises(ValidationError) as exc:
            historico.clean()

        campo = next(iter(vinculo_proibido))
        campo = campo.removesuffix("_id")

        assert campo in exc.value.message_dict

    def test_clean_rejeita_perfil_invalido(self):
        """Rejeita valores de perfil que não pertencem aos perfis válidos."""
        historico = HistoricoAcessoUsuario(perfil="PERFIL_INVALIDO")

        with pytest.raises(ValidationError) as exc:
            historico.clean()

        assert exc.value.message_dict == {
            "perfil": ["Perfil de acesso inválido."]
        }

    def test_clean_rejeita_data_fim_anterior_a_data_inicio(self):
        """Rejeita períodos cujo término antecede a data de início."""
        agora = timezone.now()
        historico = HistoricoAcessoUsuario(
            perfil=PerfilAcesso.SME,
            data_inicio=agora,
            data_fim=agora - timedelta(days=1),
        )

        with pytest.raises(ValidationError) as exc:
            historico.clean()

        assert "data_fim" in exc.value.message_dict

    def test_clean_aceita_data_fim_posterior_a_data_inicio(self):
        """Aceita períodos cujo término ocorre após a data de início."""
        agora = timezone.now()
        historico = HistoricoAcessoUsuario(
            perfil=PerfilAcesso.SME,
            data_inicio=agora,
            data_fim=agora + timedelta(days=1),
        )

        historico.clean()

    def test_str_retorna_usuario_perfil_e_data(self):
        """Retorna usuário, perfil e data de início."""
        usuario = Usuario(
            username="1234567",
            nome="Usuário de teste",
        )
        data_inicio = timezone.datetime(2026, 12, 16)

        historico = HistoricoAcessoUsuario(
            usuario=usuario,
            perfil=PerfilAcesso.SME,
            data_inicio=data_inicio,
        )

        assert str(historico) == (
            f"Usuário de teste - {historico.get_perfil_display()} (16/12/2026)"
        )
