import { expect, test } from '@playwright/test'

import { expectNoHorizontalScroll, loginAs } from './helpers'

const PASSWORD = 'uralskiy2027'

test('школьник скачивает свои данные и удаляет аккаунт', async ({ page }) => {
  const email = `e2e-bye-${Date.now()}@school.ru`
  await page.goto('/register')
  await page.getByLabel('Фамилия, имя, отчество').fill('Анна Удаляева')
  await page.getByLabel('Почта').fill(email)
  await page.getByLabel('Пароль').fill(PASSWORD)
  await page.getByLabel('Муниципалитет').selectOption('Екатеринбург')
  await page.getByLabel('Школа').fill('Школа № 2')
  await page.getByRole('combobox', { name: /^Класс/ }).selectOption('8')
  await page.getByLabel(/Даю согласие/).check()
  await page.getByLabel(/законный представитель/).check()
  await page.getByRole('button', { name: 'Зарегистрироваться' }).click()
  await expect(page).toHaveURL(/\/app/)

  await page.getByRole('link', { name: 'Профиль и мои данные' }).filter({ visible: true }).click()
  await expect(page.getByRole('heading', { name: 'Анна Удаляева' })).toBeVisible()
  await expectNoHorizontalScroll(page)

  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Скачать мои данные' }).click()
  expect((await download).suggestedFilename()).toMatch(/^navigator-data-.*\.json$/)

  await page.getByRole('button', { name: 'Выйти на всех устройствах' }).click()
  await expect(page.getByRole('status')).toContainText('закрыты')

  await page.getByRole('button', { name: 'Удалить аккаунт' }).click()
  await page.getByLabel('Введите пароль, чтобы подтвердить').fill(PASSWORD)
  await page.getByRole('button', { name: 'Удалить навсегда' }).click()
  await expect(page).toHaveURL(/\/$/)

  await page.goto('/login')
  await page.getByLabel('Почта').fill(email)
  await page.getByLabel('Пароль').fill(PASSWORD)
  await page.getByRole('button', { name: 'Войти', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('Неверный email или пароль')
})

test('администратор видит в журнале, кто открывал данные ученика', async ({ page }) => {
  await loginAs(page, 'counselor')
  await page.getByText('Артём Волков').click()
  await expect(page).toHaveURL(/\/app\/students\//)
  await page.getByRole('button', { name: 'Выйти' }).click()

  await loginAs(page, 'admin')
  await page.getByRole('link', { name: 'Журнал' }).click()
  await expectNoHorizontalScroll(page)
  await page.getByLabel('Тип события').selectOption('student.')
  await page.getByPlaceholder('Почта сотрудника').fill('counselor@demo')
  await expect(page.getByText('counselor@demo.navigator → Артём Волков').first()).toBeVisible()
})

test('восстановление пароля не раскрывает, есть ли адрес в системе', async ({ page }) => {
  await page.goto('/login')
  await page.getByRole('link', { name: 'Забыли пароль?' }).click()
  await expect(page.getByRole('heading', { name: 'Восстановление пароля' })).toBeVisible()
  await page.getByLabel('Почта').fill('nobody-here@school.ru')
  await page.getByRole('button', { name: 'Отправить ссылку' }).click()
  await expect(page.getByRole('heading', { name: 'Проверьте почту' })).toBeVisible()
  await expect(page.getByText(/Если адрес зарегистрирован/)).toBeVisible()
})
