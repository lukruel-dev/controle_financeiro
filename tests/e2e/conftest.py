import pytest

BASE_URL = "https://sensational-kitten-54e7e5.netlify.app"

@pytest.fixture(scope="session")
def base_url():
    return BASE_URL

@pytest.fixture
def page(browser):
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    pg = ctx.new_page()
    pg.goto(BASE_URL)
    pg.wait_for_load_state("networkidle")
    # Limpa localStorage para testes isolados
    pg.evaluate("localStorage.removeItem('cf_v3')")
    pg.reload()
    pg.wait_for_load_state("networkidle")
    yield pg
    ctx.close()
