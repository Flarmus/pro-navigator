import { expect, test } from '@playwright/test'

import { expectNoHorizontalScroll, loginAs } from './helpers'

const PASSWORD = 'uralskiy2027'

test('школьник регистрируется по коду класса и попадает к профориентологу', async ({ page }) => {
  const stamp = Date.now()
  const email = `e2e-student-${stamp}@school.ru`
  const name = `Полина Сидорова ${stamp}`
  await page.goto('/')
  await page.getByRole('link', { name: 'Регистрация' }).click()
  await expect(page).toHaveURL(/\/register/)
  await expectNoHorizontalScroll(page)

  await page.getByLabel('Фамилия, имя, отчество').fill(name)
  await page.getByLabel('Почта').fill(email)
  await page.getByLabel('Пароль').fill(PASSWORD)
  await page.getByLabel('Муниципалитет').selectOption('Екатеринбург')
  await page.getByLabel('Школа').fill('Лицей № 130')
  await page.getByRole('combobox', { name: /^Класс/ }).selectOption('9')
  await page.getByLabel('Код класса (если есть)').fill('demo9a')
  await page.getByLabel(/Даю согласие/).check()
  await page.getByLabel(/законный представитель/).check()
  await page.getByRole('button', { name: 'Зарегистрироваться' }).click()

  await expect(page).toHaveURL(/\/app/)
  await expect(page.getByText(name).filter({ visible: true })).toBeVisible()

  await page.getByRole('button', { name: 'Выйти' }).click()
  await loginAs(page, 'counselor')
  await expect(page.getByText('Код класса')).toBeVisible()
  await expect(page.getByText(name)).toBeVisible()
})

test('партнёр отправляет заявку, администратор одобряет, партнёр входит', async ({ page }) => {
  const email = `e2e-partner-${Date.now()}@org.ru`
  await page.goto('/register?role=partner')
  await page.getByLabel('Фамилия, имя, отчество').fill('Олег Партнёров')
  await page.getByLabel('Почта').fill(email)
  await page.getByLabel('Пароль').fill(PASSWORD)
  await page.getByLabel('Муниципалитет').selectOption('Екатеринбург')
  await page.getByLabel('Организация').selectOption({ label: 'Другая, нет в списке' })
  await page.getByLabel('Название организации').fill(`Завод E2E ${Date.now()}`)
  await page.getByLabel('Тип организации').selectOption('enterprise')
  await page.getByLabel(/Даю согласие/).check()
  await page.getByRole('button', { name: 'Отправить заявку' }).click()
  await expect(page.getByRole('heading', { name: 'Заявка отправлена' })).toBeVisible()

  // до одобрения войти нельзя
  await page.getByRole('link', { name: 'Перейти ко входу' }).click()
  await page.getByLabel('Почта').fill(email)
  await page.getByLabel('Пароль').fill(PASSWORD)
  await page.getByRole('button', { name: 'Войти', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('на рассмотрении')

  await page.goto('/')
  await loginAs(page, 'admin')
  await page.getByRole('link', { name: 'Заявки' }).click()
  const card = page.getByRole('listitem').filter({ hasText: email })
  await card.getByRole('button', { name: 'Одобрить' }).click()
  await expect(card).toHaveCount(0)
  await page.getByRole('button', { name: 'Выйти' }).click()

  await page.goto('/login?role=partner')
  await page.getByLabel('Почта').fill(email)
  await page.getByLabel('Пароль').fill(PASSWORD)
  await page.getByRole('button', { name: 'Войти', exact: true }).click()
  await expect(page).toHaveURL(/\/app/)
  await expect(page.getByText('Олег Партнёров').filter({ visible: true })).toBeVisible()
})
