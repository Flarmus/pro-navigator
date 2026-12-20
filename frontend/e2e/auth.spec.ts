import { expect, test } from '@playwright/test'

import { loginAs, ROLE_BUTTON } from './helpers'

for (const role of ['student', 'counselor', 'partner', 'admin'] as const) {
  test(`выход из аккаунта (${role}) возвращает на экран выбора роли`, async ({ page }) => {
    await loginAs(page, role)
    await page.getByRole('button', { name: 'Выйти' }).click()
    await expect(page).toHaveURL(/\/$/)
    for (const label of Object.values(ROLE_BUTTON)) {
      await expect(page.getByText(label, { exact: true })).toBeVisible()
    }
    // после выхода защищённые страницы недоступны, а вход под другой ролью работает
    await page.goto('/app')
    await expect(page).toHaveURL(/\/login$/)
    await loginAs(page, role === 'student' ? 'counselor' : 'student')
  })
}

test('неверный пароль не пускает в кабинет', async ({ page }) => {
  await page.goto('/login?role=student')
  await page.getByLabel('Почта').fill('student@demo.navigator')
  await page.getByLabel('Пароль').fill('не-тот-пароль')
  await page.getByRole('button', { name: 'Войти', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('Неверный email или пароль')
  await expect(page).toHaveURL(/\/login/)
})
