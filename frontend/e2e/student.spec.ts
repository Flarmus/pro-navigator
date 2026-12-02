import { expect, test } from '@playwright/test'

import { expectNoHorizontalScroll, loginAs } from './helpers'

test('школьник: диагностика → гипотезы → маршрут → отзыв после пробы → пересчёт', async ({ page }) => {
  await loginAs(page, 'student')
  await expect(page.getByText(/Результаты диагностики|Мои профессиональные гипотезы/).first()).toBeVisible()
  const retake = page.getByRole('button', { name: 'Пройти диагностику заново' })
  if (await retake.count()) await retake.click()

  // Критерий 1: вход — результаты диагностики (здесь — встроенный тест интересов)
  const questions = page.locator('fieldset')
  await expect(questions.first()).toBeVisible()
  const strong = new Set([0, 1, 4, 23])
  for (let i = 0; i < (await questions.count()); i++) {
    await questions.nth(i).getByText(strong.has(i) ? 'Точно про меня' : 'Не про меня', { exact: true }).click()
  }
  await page.getByRole('button', { name: 'Физика' }).click()
  await page.getByRole('button', { name: 'Информатика' }).click()
  await page.locator('textarea').fill('Собираю роботов на Arduino и хожу на робототехнику')
  await page.getByRole('button', { name: 'Сформировать гипотезы' }).click()

  await expect(page.getByText('Мои профессиональные гипотезы')).toBeVisible({ timeout: 30_000 })
  const cards = page.locator('article')
  const n = await cards.count()
  expect(n).toBeGreaterThanOrEqual(3)
  expect(n).toBeLessThanOrEqual(5)
  await expect(cards.first()).toContainText(/робот|электрон|конструктор/i)
  await expectNoHorizontalScroll(page)

  // Критерий 2: маршрут проверки по гипотезе со стадиями и реальными организациями
  await page.getByRole('link', { name: 'Открыть маршрут проверки' }).first().click()
  await expect(page.getByText('Маршруты проверки')).toBeVisible()
  await expect(page.getByText('Попробовать', { exact: true }).first()).toBeVisible()
  await expectNoHorizontalScroll(page)

  // Критерий 3: отзыв после пробы меняет уверенность в гипотезе
  await page.getByRole('button', { name: 'Был(а), оставить отзыв' }).first().click()
  const dialog = page.getByRole('dialog')
  for (const name of ['interest', 'competence', 'environment', 'future']) {
    await dialog.locator(`input[name=${name}][value="5"]`).locator('..').click()
  }
  await dialog.locator('textarea').fill('Очень понравилось, получилось собрать манипулятор')
  await dialog.getByRole('button', { name: 'Отправить отзыв' }).click()
  await expect(dialog.getByText('Спасибо за отзыв')).toBeVisible()
  await expect(dialog).toContainText(/%/)
})

test('школьник: ассистент отвечает со ссылками на источники из графа', async ({ page }) => {
  await loginAs(page, 'student')
  await page.getByRole('link', { name: 'Вопрос' }).click()
  await page.getByRole('button', { name: 'Хочу работать с животными' }).click()
  await expect(page.getByText('Источники из графа')).toBeVisible({ timeout: 30_000 })
  await expect(page.getByText('Ветеринарный врач').first()).toBeVisible()
  await expectNoHorizontalScroll(page)
})
