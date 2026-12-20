import { expect, test } from '@playwright/test'

import { expectNoHorizontalScroll, loginAs } from './helpers'

test('администратор приглашает и удаляет другого администратора', async ({ page }) => {
  const email = `e2e-admin-${Date.now()}@minobr.ru`
  await loginAs(page, 'admin')
  await page.getByRole('link', { name: 'Люди' }).click()
  await page.getByRole('tab', { name: 'Администраторы' }).click()
  await expectNoHorizontalScroll(page)

  await page.getByLabel('ФИО').fill('Мария Приглашённая')
  await page.getByLabel('Рабочая почта').fill(email)
  await page.getByRole('button', { name: 'Отправить приглашение' }).click()
  await expect(page.getByRole('status')).toContainText(email)

  const row = page.getByRole('listitem').filter({ hasText: email })
  await expect(row).toContainText('пароль ещё не задан')
  await row.getByRole('button', { name: /Удалить администратора/ }).click()
  await row.getByRole('button', { name: 'Удалить', exact: true }).click()
  await expect(row).toHaveCount(0)
})
