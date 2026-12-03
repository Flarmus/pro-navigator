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
    await expect(page).toHaveURL(/\/$/)
    await loginAs(page, role === 'student' ? 'counselor' : 'student')
  })
}
