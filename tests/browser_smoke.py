"""Recorrido del navegador sobre una base aislada. Requiere playwright y Chromium."""
from pathlib import Path
import threading
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright, expect
from test_workflow import WorkflowTests


def run():
    WorkflowTests.setUpClass()
    server = make_server("127.0.0.1", 5087, WorkflowTests.app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        test = WorkflowTests()
        _, _, email = test.staff()
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1365, "height": 1000})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto("http://127.0.0.1:5087/frontend/#reporte")
            page.get_by_role("radio", name="Digital", exact=True).check()
            page.get_by_label("¿Hay amenazas de daño grave o uso de armas?").check()
            page.get_by_role("button", name="Continuar").click()
            page.get_by_label("Fecha del suceso").fill("2026-01-01")
            page.get_by_label("Latitud", exact=True).fill("19.4")
            page.get_by_label("Longitud", exact=True).fill("-98.9")
            page.get_by_role("button", name="Continuar").click()
            page.get_by_label("Descripción de la situación").fill("Reporte de prueba visual con descripción suficiente.")
            page.locator('[name="consent"]').check()
            page.get_by_role("button", name="Enviar reporte").click()
            expect(page.get_by_role("heading", name="Tu reporte fue recibido.")).to_be_visible()
            expect(page.get_by_text("Prioridad inicial: Alta", exact=False)).to_be_visible()
            page.goto("http://127.0.0.1:5087/frontend/#login")
            page.locator('[name="email"]').fill(email)
            page.locator('[name="password"]').fill("Clave-de-prueba-123")
            page.locator('#auth-form button').click()
            expect(page.get_by_role("heading", name="Panel de administración")).to_be_visible()
            page.get_by_role("link", name="Canalización automática", exact=True).click()
            page.locator('#routing-rule-form [name="name"]').fill("Regla visual de prueba")
            page.locator('#routing-rule-form [name="institution_id"]').select_option(index=1)
            page.get_by_role("button", name="Crear regla", exact=True).click()
            expect(page.get_by_role("heading", name="Regla visual de prueba")).to_be_visible()
            page.get_by_role("button", name="Desactivar", exact=True).click()
            expect(page.get_by_role("button", name="Activar", exact=True)).to_be_visible()
            page.get_by_role("link", name="Gestión de reportes", exact=True).click()
            page.get_by_role("link", name="Ver expediente", exact=True).first.click()
            expect(page.get_by_role("heading", name="Evaluación inicial y cierre")).to_be_visible()
            page.locator('#case-form [name="status"]').select_option("Cerrado")
            page.locator('#case-form [name="action"]').fill("Cierre verificado desde navegador.")
            page.locator('#case-form [name="lessons"]').fill("Lección interna de prueba visual.")
            page.get_by_role("button", name="Guardar atención del caso").click()
            expect(page.get_by_text("Lección interna de prueba visual.", exact=True)).to_be_visible()
            Path("instance/qa").mkdir(parents=True, exist_ok=True)
            page.screenshot(path="instance/qa/expediente-desktop.png", full_page=True)
            page.set_viewport_size({"width": 390, "height": 844})
            page.screenshot(path="instance/qa/expediente-mobile.png", full_page=True)
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "Desbordamiento horizontal"
            assert not errors, errors
            browser.close()
            print("Recorrido visual completo, escritorio y móvil sin errores JavaScript.")
    finally:
        server.shutdown()
        WorkflowTests.tearDownClass()


if __name__ == "__main__":
    run()
