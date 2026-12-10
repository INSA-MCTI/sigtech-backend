from datetime import date, datetime

import pytest
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from pessoas.models import (
    Evento,
    Pessoa,
    SituacaoVinculoEnum,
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
