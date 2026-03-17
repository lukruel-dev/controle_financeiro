"""
Testes E2E para as novas funcionalidades do Controle Financeiro 2026:
  1. Parcelamento de compras
  2. Saldo Anterior / Saldo Final no Dashboard
  3. Copiar orçamento entre meses
  4. Tela de Configurações (saldos mensais + reset)
  5. Visão Anual com saldo inicial real
"""
import pytest
from playwright.sync_api import expect, Page


# ─────────────────────────────────────────────
#  HELPERS
# ─────────────────────────────────────────────
def nav_to(page: Page, section: str):
    """Clica no item de navegação pelo texto."""
    page.locator(f"text={section}").first.click()
    page.wait_for_timeout(400)


def open_new_tx(page: Page):
    """Abre o formulário de Novo Lançamento."""
    page.locator("button:has-text('Novo Lançamento'), button:has-text('Novo')").first.click()
    page.wait_for_selector(".modal", state="visible")


def fill_tx_form(page: Page, tipo="despesa", valor="300", categoria_idx=1,
                 pagamento="credito", parcelas=1, descricao="Teste"):
    """Preenche o formulário de lançamento."""
    if tipo == "receita":
        page.locator("button:has-text('+ Receita')").click()
    else:
        page.locator("button:has-text('− Despesa')").click()

    page.locator("input[type='date']").fill("2026-03-10")
    # Campo valor (CurrencyInput)
    page.locator("input[inputmode='decimal']").first.fill(valor)

    # Categoria
    cats = page.locator("select").nth(0)
    cats.select_option(index=categoria_idx)

    # Forma de pagamento
    page.locator("select").nth(1 if tipo == "despesa" else 0).select_option(pagamento)

    if pagamento == "credito" and parcelas > 1:
        page.wait_for_timeout(300)
        page.locator("select").last.select_option(str(parcelas))

    if descricao:
        page.locator("input[placeholder*='Mercado']").fill(descricao)


# ─────────────────────────────────────────────
#  1. PARCELAMENTO
# ─────────────────────────────────────────────
class TestParcelamento:
    def test_campo_parcelas_visivel_credito(self, page: Page):
        """Campo Parcelas deve aparecer ao selecionar Crédito."""
        open_new_tx(page)
        page.locator("select").nth(1).select_option("credito")
        page.wait_for_timeout(300)
        expect(page.locator("text=Parcelas")).to_be_visible()

    def test_campo_parcelas_invisivel_debito(self, page: Page):
        """Campo Parcelas NÃO deve aparecer para Débito."""
        open_new_tx(page)
        page.locator("select").nth(1).select_option("debito")
        page.wait_for_timeout(300)
        expect(page.locator("text=Parcelas")).not_to_be_visible()

    def test_parcelas_cria_multiplas_transacoes(self, page: Page):
        """Lançar 3x deve criar 3 transações no extrato."""
        open_new_tx(page)
        fill_tx_form(page, valor="300", pagamento="credito", parcelas=3,
                     descricao="Compra parcelada")
        page.locator("button:has-text('Lançar 3 parcelas')").click()
        page.wait_for_timeout(500)

        nav_to(page, "Lançamentos")
        rows = page.locator("table tbody tr")
        count = rows.count()
        assert count >= 3, f"Esperado ≥3 transações, encontrou {count}"

    def test_descricao_parcelas_numeradas(self, page: Page):
        """Cada parcela deve ter (X/N) na descrição."""
        open_new_tx(page)
        fill_tx_form(page, valor="120", pagamento="credito", parcelas=2,
                     descricao="Notebook")
        page.locator("button:has-text('Lançar 2 parcelas')").click()
        page.wait_for_timeout(500)

        nav_to(page, "Lançamentos")
        body = page.locator("table tbody").inner_text()
        assert "(1/2)" in body, "Faltou '(1/2)' na descrição da primeira parcela"
        assert "(2/2)" in body, "Faltou '(2/2)' na descrição da segunda parcela"

    def test_valor_parcelado_correto(self, page: Page):
        """3x de R$ 300 deve gerar R$ 100 por parcela."""
        open_new_tx(page)
        fill_tx_form(page, valor="300", pagamento="credito", parcelas=3,
                     descricao="Eletro")
        hint = page.locator("div.text-xs:has-text('3x de')").inner_text()
        assert "100" in hint, f"Valor por parcela incorreto: {hint}"


# ─────────────────────────────────────────────
#  2. SALDO ANTERIOR / SALDO FINAL
# ─────────────────────────────────────────────
class TestSaldoAnterior:
    def test_cards_saldo_anterior_e_final_visiveis(self, page: Page):
        """Dashboard deve exibir cards 'Saldo Anterior' e 'Saldo Final'."""
        expect(page.locator("text=Saldo Anterior")).to_be_visible()
        expect(page.locator("text=Saldo Final")).to_be_visible()

    def test_saldo_anterior_zero_sem_configuracao(self, page: Page):
        """Sem saldo configurado, Saldo Anterior deve ser R$ 0,00."""
        card = page.locator("text=Saldo Anterior").locator("..").locator("..")
        expect(card).to_contain_text("R$\xa00,00")

    def test_saldo_final_reflete_lancamentos(self, page: Page):
        """Saldo Final deve ser Saldo Anterior + Receitas - Despesas."""
        # Lança uma receita
        open_new_tx(page)
        page.locator("button:has-text('+ Receita')").click()
        page.locator("input[type='date']").fill("2026-03-05")
        page.locator("input[inputmode='decimal']").first.fill("1000")
        page.locator("select").first.select_option(index=1)
        page.locator("button:has-text('Salvar Lançamento')").click()
        page.wait_for_timeout(400)

        card = page.locator("text=Saldo Final").locator("..").locator("..")
        text = card.inner_text()
        assert "1.000" in text or "1000" in text, f"Saldo final esperado ~1000, obtido: {text}"

    def test_saldo_configurado_propagado(self, page: Page):
        """Configurar saldo inicial em Jan deve aparecer no Dashboard de Jan."""
        nav_to(page, "Configurações")
        page.wait_for_timeout(300)

        # Define R$ 5.000 em Jan/2026
        jan_row = page.locator("table tbody tr").first
        jan_input = jan_row.locator("input[inputmode='decimal']")
        jan_input.fill("5000")
        jan_row.locator("button:has-text('Salvar')").click()
        page.wait_for_timeout(500)

        # Navega para Dashboard
        page.locator(".nav-item, [class*='nav']").filter(has_text="Dashboard").first.click()
        page.wait_for_timeout(300)
        # Muda para Jan usando o primeiro botão ‹ (sidebar pode ter dois)
        prev_btn = page.locator("button:has-text('‹')").first
        for _ in range(2):
            prev_btn.click()
            page.wait_for_timeout(200)

        card = page.locator("text=Saldo Anterior").locator("..").locator("..")
        text = card.inner_text()
        assert "5.000" in text or "5000" in text, f"Saldo anterior Jan esperado 5000, obtido: {text}"


# ─────────────────────────────────────────────
#  3. COPIAR ORÇAMENTO
# ─────────────────────────────────────────────
class TestCopiarOrcamento:
    def test_botao_copiar_visivel(self, page: Page):
        """Botão 'Copiar para...' deve estar visível na tela de Orçamento."""
        nav_to(page, "Orçamento")
        expect(page.locator("button:has-text('Copiar para')")).to_be_visible()

    def test_modal_copiar_abre(self, page: Page):
        """Clicar em 'Copiar para...' deve abrir o modal."""
        nav_to(page, "Orçamento")
        page.locator("button:has-text('Copiar para')").click()
        page.wait_for_timeout(300)
        expect(page.locator("text=Copiar Orçamento")).to_be_visible()
        expect(page.locator("text=Mês de destino")).to_be_visible()

    def test_copiar_para_outro_mes(self, page: Page):
        """Copiar de Mar para Abr deve funcionar sem erros."""
        nav_to(page, "Orçamento")
        page.locator("button:has-text('Copiar para')").click()
        page.wait_for_timeout(300)

        page.locator("input[type='month']").fill("2026-04")
        page.locator("button:has-text('Aplicar')").click()
        page.wait_for_timeout(600)

        # Modal deve fechar (sucesso)
        expect(page.locator("text=Copiar Orçamento")).not_to_be_visible()

    def test_botao_aplicar_desabilitado_mesmo_mes(self, page: Page):
        """Botão Aplicar deve ser desabilitado se destino = origem."""
        nav_to(page, "Orçamento")
        page.locator("button:has-text('Copiar para')").click()
        page.wait_for_timeout(300)

        page.locator("input[type='month']").fill("2026-03")
        aplicar = page.locator("button:has-text('Aplicar')")
        assert aplicar.get_attribute("disabled") is not None, \
            "Botão Aplicar deveria estar desabilitado para o mesmo mês"


# ─────────────────────────────────────────────
#  4. TELA DE CONFIGURAÇÕES
# ─────────────────────────────────────────────
class TestConfiguracoes:
    def test_menu_configuracoes_visivel(self, page: Page):
        """Item 'Configurações' deve aparecer no menu lateral."""
        expect(page.locator("text=Configurações")).to_be_visible()

    def test_tela_configuracoes_abre(self, page: Page):
        """Clicar em Configurações deve abrir a tela correta."""
        nav_to(page, "Configurações")
        expect(page.locator("text=Saldos Iniciais por Mês")).to_be_visible()
        expect(page.locator("text=Zona de Perigo")).to_be_visible()

    def test_12_meses_exibidos(self, page: Page):
        """Tabela de saldos deve mostrar 12 linhas (Jan-Dez)."""
        nav_to(page, "Configurações")
        rows = page.locator("table tbody tr")
        assert rows.count() == 12, f"Esperado 12 meses, encontrou {rows.count()}"

    def test_salvar_saldo_inicial(self, page: Page):
        """Deve ser possível salvar um saldo inicial e ver confirmação."""
        nav_to(page, "Configurações")
        fev_row = page.locator("table tbody tr").nth(1)
        fev_input = fev_row.locator("input[inputmode='decimal']")
        fev_input.fill("2500")
        fev_row.locator("button:has-text('Salvar')").click()
        page.wait_for_timeout(600)
        expect(fev_row.locator("button:has-text('✓')")).to_be_visible()

    def test_botao_auto_aparece_apos_salvar(self, page: Page):
        """Após salvar um saldo manual, botão 'Auto' deve aparecer."""
        nav_to(page, "Configurações")
        mar_row = page.locator("table tbody tr").nth(2)
        mar_row.locator("input[inputmode='decimal']").fill("3000")
        mar_row.locator("button:has-text('Salvar')").click()
        page.wait_for_timeout(700)
        expect(mar_row.locator("button:has-text('Auto')")).to_be_visible()

    def test_botao_auto_remove_saldo_manual(self, page: Page):
        """Clicar em 'Auto' deve remover o saldo manual."""
        nav_to(page, "Configurações")
        row = page.locator("table tbody tr").nth(3)
        row.locator("input[inputmode='decimal']").fill("1000")
        row.locator("button:has-text('Salvar')").click()
        page.wait_for_timeout(700)
        row.locator("button:has-text('Auto')").click()
        page.wait_for_timeout(400)
        expect(row.locator("button:has-text('Auto')")).not_to_be_visible()

    def test_botao_reset_existe(self, page: Page):
        """Botão de reset de dados deve existir na zona de perigo."""
        nav_to(page, "Configurações")
        expect(page.locator("button:has-text('Apagar todos os dados')")).to_be_visible()


# ─────────────────────────────────────────────
#  5. VISÃO ANUAL COM SALDO INICIAL
# ─────────────────────────────────────────────
class TestVisaoAnual:
    def test_visao_anual_abre(self, page: Page):
        """Tela Visão Anual deve carregar corretamente."""
        nav_to(page, "Visão Anual")
        expect(page.locator("text=Visão Anual — 2026")).to_be_visible()

    def test_grafico_saldo_acumulado_presente(self, page: Page):
        """Gráfico 'Evolução do Saldo Acumulado' deve estar visível."""
        nav_to(page, "Visão Anual")
        expect(page.locator("text=Evolução do Saldo Acumulado")).to_be_visible()

    def test_tabela_12_meses(self, page: Page):
        """Tabela anual deve ter 12 linhas de dados + 1 total."""
        nav_to(page, "Visão Anual")
        rows = page.locator("table tbody tr")
        assert rows.count() == 13, f"Esperado 13 linhas (12 meses + total), encontrou {rows.count()}"

    def test_saldo_acumulado_com_saldo_inicial(self, page: Page):
        """Com saldo inicial definido, coluna 'Saldo Acum.' deve refletir o valor."""
        # Define saldo inicial Jan = 10000
        nav_to(page, "Configurações")
        jan_row = page.locator("table tbody tr").first
        jan_row.locator("input[inputmode='decimal']").fill("10000")
        jan_row.locator("button:has-text('Salvar')").click()
        page.wait_for_timeout(500)

        nav_to(page, "Visão Anual")
        page.wait_for_timeout(400)
        # Primeira linha (JAN) - coluna Saldo Acum deve conter o saldo inicial
        first_row = page.locator("table tbody tr").first
        text = first_row.inner_text()
        assert "10.000" in text or "10000" in text, \
            f"Saldo acumulado Jan deveria refletir 10000, obtido: {text}"
