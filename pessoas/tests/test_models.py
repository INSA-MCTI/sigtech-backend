from datetime import date, datetime, timedelta

import pytest
from django.contrib.auth import authenticate, get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.utils import timezone

from pessoas.models import (
    Contato,
    Endereco,
    EscolaridadeEnum,
    EstadoEnum,
    Evento,
    Formacao,
    Pessoa,
    SituacaoVinculoEnum,
    TitulacaoEnum,
    Usuario,
    Vinculo,
)


class VinculoTest(TestCase):
    def setUp(self):
        self.pessoa = Pessoa.objects.create(
            nome='João Silva',
            cpf='12356789111',
            data_nascimento=date(1990, 5, 10),
            sexo='M',
        )

    def test_servidor_sem_data_final(self):
        vinculo = Vinculo.objects.create(
            pessoa=self.pessoa,
            tipo_vinculo=Vinculo.VinculoTrabalhoEnum.SERVIDOR,
            situacao=SituacaoVinculoEnum.ATIVO,
            data_inicio=date(2026, 1, 1),
            data_fim=None,
        )

        vinculo.refresh_from_db()
        assert vinculo.data_fim is None

    def test_data_final_posterior(self):
        vinculo = Vinculo.objects.create(
            pessoa=self.pessoa,
            tipo_vinculo=Vinculo.VinculoTrabalhoEnum.ESTAGIARIO,
            situacao=SituacaoVinculoEnum.ATIVO,
            data_inicio=date(2026, 1, 1),
            data_fim=date(2027, 1, 1),
        )

        vinculo.refresh_from_db()
        assert vinculo.data_fim > vinculo.data_inicio

    def test_datas_iguais(self):
        vinculo = Vinculo.objects.create(
            pessoa=self.pessoa,
            tipo_vinculo=Vinculo.VinculoTrabalhoEnum.ESTAGIARIO,
            situacao=SituacaoVinculoEnum.ATIVO,
            data_inicio=date(2026, 1, 1),
            data_fim=date(2026, 1, 1),
        )

        vinculo.refresh_from_db()

        assert vinculo.data_fim == vinculo.data_inicio

    def test_data_final_anterior(self):
        with pytest.raises(IntegrityError), transaction.atomic():
            Vinculo.objects.create(
                pessoa=self.pessoa,
                tipo_vinculo=Vinculo.VinculoTrabalhoEnum.ESTAGIARIO,
                situacao=SituacaoVinculoEnum.ATIVO,
                data_inicio=date(2026, 1, 1),
                data_fim=date(2025, 1, 1),
            )

    def test_representacao_textual(self):
        vinculo = Vinculo(
            pessoa=self.pessoa,
            tipo_vinculo=Vinculo.VinculoTrabalhoEnum.SERVIDOR,
            situacao=SituacaoVinculoEnum.ATIVO,
            data_inicio=date(2026, 1, 1),
        )

        assert str(vinculo) == 'João Silva - Servidor'


class EventoTest(TestCase):
    def setUp(self):
        # make_aware converte a data e hora para o fuso horário
        # configurado no Django
        self.dt_inicio = timezone.make_aware(datetime(2026, 1, 1, 10, 0))

        self.dt_fim = timezone.make_aware(datetime(2026, 12, 10, 12, 0))

    def test_data_final_posterior(self):
        evento = Evento.objects.create(
            titulo='Evento Teste',
            tipo=Evento.TipoEvento.TREINAMENTO,
            dt_inicio=self.dt_inicio,
            dt_fim=self.dt_fim,
        )
        evento.refresh_from_db()
        assert evento.dt_fim > evento.dt_inicio

    def test_datas_iguais(self):
        evento = Evento.objects.create(
            titulo='Evento Teste',
            tipo=Evento.TipoEvento.TREINAMENTO,
            dt_inicio=self.dt_inicio,
            dt_fim=self.dt_inicio,
        )
        evento.refresh_from_db()
        assert evento.dt_fim == evento.dt_inicio

    def test_data_final_anterior(self):
        with pytest.raises(IntegrityError), transaction.atomic():
            Evento.objects.create(
                titulo='Treinamento institucional',
                tipo=Evento.TipoEvento.TREINAMENTO,
                dt_inicio=self.dt_fim,
                dt_fim=self.dt_inicio,
            )

    def test_evento_sem_data_final(self):
        with pytest.raises(IntegrityError), transaction.atomic():
            Evento.objects.create(
                titulo='Treinamento institucional',
                tipo=Evento.TipoEvento.TREINAMENTO,
                dt_inicio=self.dt_inicio,
                dt_fim=None,
            )

    def test_representacao_textual(self):
        evento = Evento(
            titulo='Treinamento institucional',
            tipo=Evento.TipoEvento.TREINAMENTO,
            dt_inicio=self.dt_inicio,
            dt_fim=self.dt_fim,
        )

        assert str(evento) == 'Treinamento institucional'


class PessoaTest(TestCase):
    def setUp(self):
        # objects.create não é usado ainda para permitir a validação do CPF
        # antes de salvar no banco de dados
        self.pessoa = Pessoa(
            nome='João Silva',
            cpf='12345678909',
            data_nascimento=date(1990, 5, 10),
            sexo='M',
        )

    def test_cpf_valido(self):
        # Teste passa se nenhuma exceção for levantada
        self.pessoa.full_clean()  # os campos do model

    def test_cpf_tamanho_invalido(self):
        self.pessoa.cpf = '123456789'

        with pytest.raises(ValidationError) as erro:
            self.pessoa.full_clean()

        assert 'cpf' in erro.value.message_dict

    def test_cpf_primeiro_digito_invalido(self):
        self.pessoa.cpf = '12345678911'

        with pytest.raises(ValidationError) as erro:
            self.pessoa.full_clean()

        assert 'cpf' in erro.value.message_dict

    def test_cpf_segundo_digito_invalido(self):
        self.pessoa.cpf = '12345678900'

        with pytest.raises(ValidationError) as erro:
            self.pessoa.full_clean()

        assert 'cpf' in erro.value.message_dict

    def test_cpf_com_letras(self):
        self.pessoa.cpf = '123456789AB'

        with pytest.raises(ValidationError) as erro:
            self.pessoa.full_clean()

        assert 'cpf' in erro.value.message_dict

    def test_cpf_digitos_iguais(self):
        self.pessoa.cpf = '11111111111'

        with pytest.raises(ValidationError) as erro:
            self.pessoa.full_clean()

        assert 'cpf' in erro.value.message_dict

    def test_cpf_duplicado_validacao(self):
        self.pessoa.save()
        outra_pessoa = Pessoa(
            nome='José Souza',
            cpf=self.pessoa.cpf,
            data_nascimento=date(1992, 8, 15),
            sexo='F',
        )

        with pytest.raises(ValidationError) as erro:
            outra_pessoa.full_clean()  # validação antes de salvar
        assert 'cpf' in erro.value.message_dict

    def test_cpf_duplicado_bd(self):
        self.pessoa.save()
        with pytest.raises(IntegrityError), transaction.atomic():
            Pessoa.objects.create(
                nome='Maria Souza',
                cpf=self.pessoa.cpf,
                data_nascimento=date(1992, 8, 15),
                sexo='F',
            )

    def test_cpf_tamanho_excedido(self):
        self.pessoa.cpf = '123456789091'
        with pytest.raises(ValidationError) as erro:
            self.pessoa.full_clean()

        assert 'cpf' in erro.value.message_dict

    def test_representacao_textual(self):
        assert str(self.pessoa) == 'João Silva'

    def test_data_nascimento_passado(self):
        self.pessoa.data_nascimento = (
            # timedelta faz operação entre datas
            timezone.localdate() - timedelta(days=365)
        )
        self.pessoa.full_clean()

    def test_data_nascimento_atual(self):
        self.pessoa.data_nascimento = timezone.localdate()
        self.pessoa.full_clean()

    def test_data_nascimento_futura(self):
        self.pessoa.data_nascimento = timezone.localdate() + timedelta(days=1)
        with pytest.raises(ValidationError) as erro:
            self.pessoa.full_clean()

        assert 'data_nascimento' in erro.value.message_dict

    def test_data_nascimento_nula(self):
        self.pessoa.data_nascimento = None
        with pytest.raises(ValidationError) as erro:
            self.pessoa.full_clean()
        assert 'data_nascimento' in erro.value.message_dict


class ContatoTest(TestCase):
    def setUp(self):
        self.pessoa = Pessoa.objects.create(
            nome='Maria Silva',
            cpf='12345678909',
            data_nascimento=date(1990, 5, 10),
            sexo='F',
        )

        self.contato = Contato(
            pessoa=self.pessoa,
            telefone='83991234567',
            email='maria@example.com',
        )

    def test_telefone_celular_valido(self):
        self.contato.telefone = '83991234567'
        self.contato.full_clean()
        # Teste passa se nenhuma exceção for levantada

    def test_telefone_fixo_valido(self):
        self.contato.telefone = '8333211234'
        self.contato.full_clean()

    def test_telefone_tamanho_insuficiente(self):
        self.contato.telefone = '8399123'
        with pytest.raises(ValidationError) as erro:
            self.contato.full_clean()

        # Verificando se o erro é igual ao do código no validators
        assert (
            erro.value.error_dict['telefone'][0].code
            == 'telefone_tamanho_invalido'
        )

    def test_telefone_tamanho_excedido(self):
        self.contato.telefone = '839912346778983'
        with pytest.raises(ValidationError) as erro:
            self.contato.full_clean()

        assert 'telefone' in erro.value.message_dict

    def test_telefone_com_letras(self):
        self.contato.telefone = '83991234ABCD'
        with pytest.raises(ValidationError) as erro:
            self.contato.full_clean()

        assert (
            erro.value.error_dict['telefone'][0].code
            == 'telefone_digitos_invalidos'
        )

    def test_telefone_com_formatacao(self):
        self.contato.telefone = '(83) 99123-4567'
        with pytest.raises(ValidationError) as erro:
            self.contato.full_clean()

        assert 'telefone' in erro.value.message_dict

    def test_telefone_duplicado_validacao(self):
        self.contato.save()
        outro_contato = Contato(
            pessoa=self.pessoa,
            telefone=self.contato.telefone,
            email='outro@example.com',
        )

        with pytest.raises(ValidationError) as erro:
            outro_contato.full_clean()

        assert erro.value.error_dict['telefone'][0].code == 'unique'

    def test_telefone_duplicado_bd(self):
        self.contato.save()
        with pytest.raises(IntegrityError), transaction.atomic():
            Contato.objects.create(
                pessoa=self.pessoa,
                telefone=self.contato.telefone,
                email='outro@example.com',
            )

    def test_email_valido(self):
        self.contato.email = 'maria@example.com'
        self.contato.full_clean()

    def test_email_invalido(self):
        self.contato.email = 'mariaexample.com'

        with pytest.raises(ValidationError) as erro:
            self.contato.full_clean()

        # O código invalid já é fornecido pelo Django
        assert erro.value.error_dict['email'][0].code == 'invalid'

    def test_email_duplicado_validacao(self):
        self.contato.save()
        outro_contato = Contato(
            pessoa=self.pessoa,
            telefone='83998765432',
            email=self.contato.email,
        )

        with pytest.raises(ValidationError) as erro:
            outro_contato.full_clean()

        assert erro.value.error_dict['email'][0].code == 'unique'

    def test_email_duplicado_bd(self):
        self.contato.save()
        with pytest.raises(IntegrityError), transaction.atomic():
            Contato.objects.create(
                pessoa=self.pessoa,
                telefone='83998765432',
                email=self.contato.email,
            )

    def test_representacao_textual(self):
        esperado = f'{self.pessoa.nome} - {self.contato.email}'

        assert str(self.contato) == esperado

    def test_exclusao_cascata(self):
        self.contato.save()
        contato_id = self.contato.pk
        self.pessoa.delete()
        assert not Contato.objects.filter(pk=contato_id).exists()


class FormacaoTest(TestCase):
    def setUp(self):
        self.pessoa = Pessoa.objects.create(
            nome='Carlos Souza',
            cpf='12345678909',
            data_nascimento=date(1985, 3, 15),
            sexo='M',
        )

        self.formacao = Formacao(
            pessoa=self.pessoa,
            escolaridade=EscolaridadeEnum.ENSINO_SUPERIOR_COMPLETO,
            titulacao=TitulacaoEnum.MESTRADO,
        )

    def test_medio_sem_titulacao(self):
        self.formacao.escolaridade = EscolaridadeEnum.ENSINO_MEDIO_COMPLETO
        self.formacao.titulacao = ''
        self.formacao.full_clean()

    def test_medio_com_tecnico(self):
        self.formacao_escolaridade = EscolaridadeEnum.ENSINO_MEDIO_COMPLETO
        self.formacao.titulacao = TitulacaoEnum.TECNICO
        self.formacao.full_clean()

    def test_superior_sem_titulacao(self):
        self.formacao.titulacao = ''
        self.formacao.full_clean()

    def test_superior_com_mestrado(self):
        self.formacao.full_clean()

    def test_superior_com_tecnico(self):
        self.formacao.titulacao = TitulacaoEnum.TECNICO
        self.formacao.full_clean()

    def test_superior_com_especializacao(self):
        self.formacao.titulacao = TitulacaoEnum.ESPECIALIZACAO
        self.formacao.full_clean()

    def test_superior_com_doutorado(self):
        self.formacao.titulacao = TitulacaoEnum.DOUTORADO
        self.formacao.full_clean()

    def _verificar_titulacao_incompativel(self, titulacao):
        self.formacao.escolaridade = EscolaridadeEnum.ENSINO_MEDIO_COMPLETO
        self.formacao.titulacao = titulacao

        with pytest.raises(ValidationError) as erro:
            self.formacao.full_clean()

        # O é usado para erros de validação no modelo como um todo
        # e não somente em um dos campos do modelo
        assert '__all__' in erro.value.message_dict

    def test_medio_com_especializacao(self):
        self._verificar_titulacao_incompativel(TitulacaoEnum.ESPECIALIZACAO)

    def test_medio_com_mestrado(self):
        self._verificar_titulacao_incompativel(TitulacaoEnum.MESTRADO)

    def test_medio_com_doutorado(self):
        self._verificar_titulacao_incompativel(TitulacaoEnum.DOUTORADO)

    def test_escolaridade_invalida(self):
        self.formacao.escolaridade = 'X'

        with pytest.raises(ValidationError) as erro:
            self.formacao.full_clean()

        # Código invalid_choice já é fornecido pelo próprio Django
        assert (
            erro.value.error_dict['escolaridade'][0].code == 'invalid_choice'
        )

    def test_titulacao_invalida(self):
        self.formacao.titulacao = 'X'

        with pytest.raises(ValidationError) as erro:
            self.formacao.full_clean()

        assert erro.value.error_dict['titulacao'][0].code == 'invalid_choice'

    def test_escolaridade_obrigatoria(self):
        self.formacao.escolaridade = ''

        with pytest.raises(ValidationError) as erro:
            self.formacao.full_clean()

        # Código blank indica que o campo não permite valores vazios
        assert erro.value.error_dict['escolaridade'][0].code == 'blank'

    def test_titulacao_incompativel_bd(self):
        self.formacao.escolaridade = EscolaridadeEnum.ENSINO_MEDIO_COMPLETO
        self.formacao.titulacao = TitulacaoEnum.DOUTORADO
        with pytest.raises(IntegrityError), transaction.atomic():
            self.formacao.save()

    def test_formacao_duplicada_validacao(self):
        self.formacao.save()

        outra_formacao = Formacao(
            pessoa=self.pessoa,
            escolaridade=EscolaridadeEnum.ENSINO_MEDIO_COMPLETO,
            titulacao=TitulacaoEnum.TECNICO,
        )
        with pytest.raises(ValidationError) as erro:
            outra_formacao.full_clean()

        assert erro.value.error_dict['pessoa'][0].code == 'unique'

    def test_formacao_duplicada_bd(self):
        self.formacao.save()

        with pytest.raises(IntegrityError), transaction.atomic():
            Formacao.objects.create(
                pessoa=self.pessoa,
                escolaridade=EscolaridadeEnum.ENSINO_MEDIO_COMPLETO,
                titulacao=TitulacaoEnum.TECNICO,
            )

    def test_representacao_textual_com_titulacao(self):
        esperado = 'Carlos Souza - Superior Completo - Mestrado'

        assert str(self.formacao) == esperado

    def test_representacao_textual_sem_titulacao(self):
        self.formacao.titulacao = ''

        esperado = 'Carlos Souza - Superior Completo'
        assert str(self.formacao) == esperado

    def test_exclusao_em_cascata(self):
        self.formacao.save()

        formacao_id = self.formacao.pk
        self.pessoa.delete()

        assert not Formacao.objects.filter(pk=formacao_id).exists()


class EnderecoTest(TestCase):
    def setUp(self):
        self.pessoa = Pessoa.objects.create(
            nome='Carlos Souza',
            cpf='12345678909',
            data_nascimento=date(1990, 5, 10),
        )

        self.endereco = Endereco(
            pessoa=self.pessoa,
            cep='58400123',
            logradouro='Rua 13 de maio',
            numero='123',
            complemento='Apartamento 102',
            bairro='Centro',
            cidade='Campina Grande',
            estado=EstadoEnum.PARAIBA,
        )

    def test_cep_valido(self):
        self.endereco.full_clean()

    def test_cep_iniciado_zeros(self):
        self.endereco.cep = '00321567'
        self.endereco.full_clean()

    def test_cep_invalido_bd(self):
        ceps_invalidos = ['5840012', '5840012345', '5840012A']
        for cep in ceps_invalidos:
            with self.subTest(cep=cep):
                self.endereco.cep = cep
                with pytest.raises(IntegrityError), transaction.atomic():
                    self.endereco.save()

    def test_cep_digitos_insuficientes(self):
        self.endereco.cep = '5840012'

        with pytest.raises(ValidationError) as erro:
            self.endereco.full_clean()

        assert erro.value.error_dict['cep'][0].code == 'cep_tamanho_invalido'

    def test_cep_digitos_excedentes(self):

        self.endereco.cep = '5840012345'
        with pytest.raises(ValidationError) as erro:
            self.endereco.full_clean()

        assert 'cep' in erro.value.message_dict

    def test_cep_com_letras(self):
        self.endereco.cep = '5840012A'

        with pytest.raises(ValidationError) as erro:
            self.endereco.full_clean()

        assert erro.value.error_dict['cep'][0].code == 'cep_digitos_invalidos'

    def test_cep_sem_digitos(self):
        self.endereco.cep = ''
        with pytest.raises(ValidationError) as erro:
            self.endereco.full_clean()

        # Erro já do próprio Django
        assert erro.value.error_dict['cep'][0].code == 'blank'

    def test_cep_com_formatacao(self):
        self.endereco.cep = '58400-123'

        with pytest.raises(ValidationError) as erro:
            self.endereco.full_clean()

        assert 'cep' in erro.value.message_dict

    def test_estado_valido(self):
        self.endereco.estado = EstadoEnum.PERNAMBUCO
        self.endereco.full_clean()

    def test_estado_invalido(self):
        self.endereco.estado = 'XX'
        with pytest.raises(ValidationError) as erro:
            self.endereco.full_clean()

        assert erro.value.error_dict['estado'][0].code == 'invalid_choice'

    def test_estado_invalido_bd(self):
        self.endereco.estado = 'XX'

        with pytest.raises(IntegrityError), transaction.atomic():
            self.endereco.save()

    def test_complemento_opcional(self):
        self.endereco.complemento = ''
        self.endereco.full_clean()
        self.endereco.save()
        self.endereco.refresh_from_db()
        assert self.endereco.complemento is not None
        assert not self.endereco.complemento

    # VERIFICAR NOVAMENTE
    def _verifica_campo_obrigatorio(self, campo: str):
        setattr(self.endereco, campo, '')
        with pytest.raises(ValidationError) as erro:
            self.endereco.full_clean()

        assert erro.value.error_dict[campo][0].code == 'blank'

    def test_campos_obrigatorios(self):
        campos = ['logradouro', 'numero', 'bairro', 'cidade']
        for campo in campos:
            with self.subTest(campo=campo):
                self._verifica_campo_obrigatorio(campo)

    # Valida o campo e verifica no banco de dados
    def test_endereco_sem_numero(self):
        self.endereco.numero = 'S/N'
        self.endereco.full_clean()
        self.endereco.save()
        self.endereco.refresh_from_db()

        assert self.endereco.numero == 'S/N'

    def test_endereco_duplicado(self):
        self.endereco.save()
        outro_endereco = Endereco(
            pessoa=self.pessoa,
            cep='58400234',
            logradouro='Rua das Flores',
            numero='456',
            bairro='Centro',
            cidade='Campina Grande',
            estado=EstadoEnum.PARAIBA,
        )
        with pytest.raises(ValidationError) as erro:
            outro_endereco.full_clean()

        assert erro.value.error_dict['pessoa'][0].code == 'unique'

    def test_endereco_duplicado_bd(self):
        self.endereco.save()
        with pytest.raises(IntegrityError), transaction.atomic():
            Endereco.objects.create(
                pessoa=self.pessoa,
                cep='58400234',
                logradouro='Rua das Flores',
                numero='456',
                bairro='Centro',
                cidade='Campina Grande',
                estado=EstadoEnum.PARAIBA,
            )

    def test_representacao_textual(self):
        esperado = 'Rua 13 de maio, 123 - Campina Grande/PB'
        assert str(self.endereco) == esperado

    def test_exclusao_cascata(self):
        self.endereco.save()
        endereco_id = self.endereco.pk
        self.pessoa.delete()
        assert not Endereco.objects.filter(pk=endereco_id).exists()


class UsuarioTest(TestCase):
    def setUp(self):
        self.pessoa = Pessoa.objects.create(
            nome='Carlos Souza',
            cpf='12345678909',
            data_nascimento=date(1990, 5, 10),
        )

        self.conta = get_user_model().objects.create_user(
            username='carlos.souza',
            password='SenhaTeste123!',
        )

        self.usuario = Usuario(
            pessoa=self.pessoa,
            conta=self.conta,
        )

    def test_usuario_valido(self):
        self.usuario.full_clean()
        self.usuario.save()

        assert self.usuario.pk is not None

    def test_pessoa_sem_conta(self):
        assert not Usuario.objects.filter(
            pessoa=self.pessoa,
        ).exists()

    def test_pessoa_duplicada(self):
        self.usuario.save()
        outra_conta = get_user_model().objects.create_user(
            username='outra.conta',
            password='SenhaTeste123!',
        )
        outro_usuario = Usuario(
            pessoa=self.pessoa,
            conta=outra_conta,
        )
        with pytest.raises(ValidationError) as erro:
            outro_usuario.full_clean()
        assert erro.value.error_dict['pessoa'][0].code == 'unique'

    def test_pessoa_duplicada_bd(self):
        self.usuario.save()
        outra_conta = get_user_model().objects.create_user(
            username='outra.conta',
            password='SenhaTeste123!',
        )
        with pytest.raises(IntegrityError), transaction.atomic():
            Usuario.objects.create(pessoa=self.pessoa, conta=outra_conta)

    def test_conta_duplicada_validacao(self):
        self.usuario.save()

        outra_pessoa = Pessoa.objects.create(
            nome='Maria Silva',
            cpf='52998224725',
            data_nascimento=date(1995, 6, 15),
        )

        outro_usuario = Usuario(
            pessoa=outra_pessoa,
            conta=self.conta,
        )

        with pytest.raises(ValidationError) as erro:
            outro_usuario.full_clean()

        assert erro.value.error_dict['conta'][0].code == 'unique'

    def test_conta_duplicada_bd(self):
        self.usuario.save()

        outra_pessoa = Pessoa.objects.create(
            nome='Maria Silva',
            cpf='52998224725',
            data_nascimento=date(1995, 6, 15),
        )

        with pytest.raises(IntegrityError), transaction.atomic():
            Usuario.objects.create(pessoa=outra_pessoa, conta=self.conta)

    def test_exclusao_pessoa_protegida(self):
        self.usuario.save()

        with pytest.raises(ProtectedError):
            self.pessoa.delete()

        assert Pessoa.objects.filter(pk=self.pessoa.pk).exists()

    def test_exclusao_conta_protegida(self):
        self.usuario.save()

        with pytest.raises(ProtectedError):
            self.conta.delete()

        assert get_user_model().objects.filter(pk=self.pessoa.pk).exists()

    def test_desativacao_conta(self):
        self.usuario.save()

        self.conta.is_active = False
        self.conta.save(update_fields=['is_active'])
        self.conta.refresh_from_db()

        assert not self.conta.is_active
        assert Usuario.objects.filter(pk=self.usuario.pk).exists()

    def test_autenticacao_conta_desativada(self):
        self.usuario.save()
        self.conta.is_active = False

        self.conta.save(update_fields=['is_active'])

        resultado = authenticate(
            username=self.conta.get_username(), password='SenhaTeste123!'
        )

        assert resultado is None

    def test_reativacao_conta(self):
        self.usuario.save()
        self.conta.is_active = False
        self.conta.save(update_fields=['is_active'])

        self.conta.is_active = True
        self.conta.save(update_fields=['is_active'])
        self.conta.refresh_from_db()

        resultado = authenticate(
            username=self.conta.get_username(),
            password='SenhaTeste123!',
        )

        assert self.conta.is_active
        assert resultado == self.conta

    def test_preservacao_pessoa_ao_excluir_usuario(self):
        self.usuario.save()

        usuario_id = self.usuario.pk
        pessoa_id = self.pessoa.pk
        conta_id = self.conta.pk

        self.usuario.delete()

        assert not Usuario.objects.filter(pk=usuario_id).exists()
        assert Pessoa.objects.filter(pk=pessoa_id).exists()
        assert get_user_model().objects.filter(pk=conta_id).exists()

    def test_preservacao_historico_funcional(self):
        self.usuario.save()

        vinculo = Vinculo.objects.create(
            pessoa=self.pessoa,
            tipo_vinculo='S',
            situacao=SituacaoVinculoEnum.INATIVO,
            data_inicio=date(2020, 1, 10),
            data_fim=date(2025, 12, 10),
        )

        self.conta.is_active = False
        self.conta.save(update_fields=['is_active'])
        self.conta.refresh_from_db()

        assert not self.conta.is_active
        assert Pessoa.objects.filter(pk=self.pessoa.pk).exists()
        assert Usuario.objects.filter(pk=self.usuario.pk).exists()
        assert Vinculo.objects.filter(pk=vinculo.pk).exists()

        vinculo.refresh_from_db()

        assert vinculo.situacao == SituacaoVinculoEnum.INATIVO
        assert vinculo.data_inicio == date(2020, 1, 10)
        assert vinculo.data_fim == date(2025, 12, 10)

    def test_representacao_textual(self):
        esperado = 'Carlos Souza - carlos.souza'
        assert str(self.usuario) == esperado
