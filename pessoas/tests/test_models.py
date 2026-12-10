from datetime import date

import pytest
from django.db import IntegrityError, transaction
from django.test import TestCase

from pessoas.models import Pessoa, SituacaoVinculoEnum, Vinculo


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
