from urllib.parse import urlparse, parse_qs

from selenium.common import WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support.wait import WebDriverWait

from rpa_worker.pages import NewCustomerPage
from rpa_worker.exceptions import BusinessException, SystemException
from shared.schemas.customer import Customer


def extract_socid(url: str) -> int | None:
    qs = parse_qs(urlparse(url).query)
    return int(qs["socid"][0]) if "socid" in qs else None

def register_customer(
        driver: WebDriver,
        base_url_,
        schema: Customer
) -> int | None:
    try:
        page = NewCustomerPage(driver, base_url_)
        page.open()
        page.fill(schema)
        page.submit()
        WebDriverWait(driver, 10).until(
            lambda d: "socid=" in d.current_url
                      or len(d.find_elements(By.CSS_SELECTOR, ".jnotify-notification-error")) > 0
        )

        # print(driver.current_url)  # куда перекинуло после сохранения?

        socid = extract_socid(driver.current_url)
        if socid is None:
            error = page.read_error_message()
            raise BusinessException(error or "Клиент не создан")
        return socid
    except WebDriverException as e:
        raise SystemException(str(e)) from e
