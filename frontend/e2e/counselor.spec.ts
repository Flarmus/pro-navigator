import { expect, test } from '@playwright/test'

import { expectNoHorizontalScroll, loginAs } from './helpers'

test('профориентолог видит учеников, правит маршрут и оставляет комментарий', async ({ page }) => {
  await loginAs(page, 'counselor')
  await expect(page.getByText('Мои подопечные')).toBeVisible()
  await expect(page.getByText('София Лебедева')).toBeVisible()
  await expectNoHorizontalScroll(page)

  // Критерий 4: видит маршрут ученика и редактирует его
  await page.getByText('София Лебедева').click()
  await expect(page.getByText('Изменить статус').first()).toBeVisible()
  const title = `Встреча с дизайнером ${Date.now()}`
  await page.getByRole('button', { name: /^Шаг$/ }).first().click()
  await page.getByRole('button', { name: 'Свой шаг' }).click()
  await page.getByLabel('Название шага').fill(title)
  await page.getByRole('button', { name: 'Добавить', exact: true }).click()
  await expect(page.getByText(title)).toBeVisible()

  const comment = `Обсудим на консультации ${Date.now()}`
  await page.getByRole('textbox', { name: 'Комментарий' }).first().fill(comment)
  await page.getByLabel('Отправить комментарий').first().click()
  await expect(page.getByText(comment)).toBeVisible()

  await page.getByRole('tab', { name: /Журнал/ }).click()
  await expect(page.getByText(title).first()).toBeVisible()
  await expectNoHorizontalScroll(page)
})
