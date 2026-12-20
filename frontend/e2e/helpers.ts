import { expect, type Page } from '@playwright/test'

export const ROLE_BUTTON = {
  student: 'Я школьник',
  counselor: 'Я профориентолог',
  partner: 'Я партнёр',
  admin: 'Администратор',
} as const

// Демо-аккаунты из сида (backend/app/seed/users.py)
const DEMO_PASSWORD = 'demo12345'

export async function loginAs(page: Page, role: keyof typeof ROLE_BUTTON) {
  await page.goto('/')
  await page.getByText(ROLE_BUTTON[role], { exact: true }).click()
  await expect(page).toHaveURL(new RegExp(`/login\\?role=${role}`))
  await page.getByLabel('Почта').fill(`${role}@demo.navigator`)
  await page.getByLabel('Пароль').fill(DEMO_PASSWORD)
  await page.getByRole('button', { name: 'Войти', exact: true }).click()
  await expect(page).toHaveURL(/\/app/)
}

/** Страница не должна прокручиваться по горизонтали на телефоне. */
export async function expectNoHorizontalScroll(page: Page) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  expect(overflow, 'горизонтальная прокрутка').toBeLessThanOrEqual(1)
}
