import { expect, test } from '@playwright/test'

import { expectNoHorizontalScroll, loginAs } from './helpers'

test('партнёр публикует событие, администратор одобряет, событие появляется в графе', async ({ browser }) => {
  const title = `Профпроба «Ветеринар на один день» ${Date.now()}`

  // Критерий 6: партнёр сам поставляет актуальные данные
  const partner = await browser.newPage()
  await loginAs(partner, 'partner')
  await expect(partner.getByText('Кабинет партнёра')).toBeVisible()
  await expectNoHorizontalScroll(partner)
  await partner.getByRole('link', { name: 'Новое событие' }).click()
  await partner.locator('input').first().fill(title)
  await partner
    .locator('textarea')
    .first()
    .fill('Помогаем врачу на приёме в ветеринарной клинике: осмотр животных, прививки, уход за пациентами.')
  await partner.getByRole('button', { name: /Подобрать ИИ/ }).click()
  await expect(partner.getByText('Подсказка ИИ — нажмите, чтобы добавить:')).toBeVisible()
  await partner.getByRole('button', { name: /Ветеринарный врач \d+%/ }).click()
  await partner.getByRole('button', { name: 'Отправить на модерацию' }).click()
  await expect(partner).toHaveURL(/\/app$/)
  await partner.getByRole('button', { name: 'На модерации' }).click()
  await expect(partner.getByText(title)).toBeVisible()

  // Критерий 5: в граф попадают только проверенные данные
  const admin = await browser.newPage()
  await loginAs(admin, 'admin')
  await admin.getByRole('link', { name: 'Модерация' }).click()
  const item = admin.locator('li', { hasText: title })
  await item.getByRole('button', { name: 'Опубликовать' }).click()
  await expect(item).toHaveCount(0)

  const graph = await admin.request.get('/api/graph/opportunities?profession=veterinarian')
  expect((await graph.json()).map((o: { title: string }) => o.title)).toContain(title)

  await partner.reload()
  await expect(partner.locator('li', { hasText: title }).getByText('Опубликовано')).toBeVisible()
})

test('партнёр видит предпросмотр импорта CSV с ошибками и дублями', async ({ page }) => {
  await loginAs(page, 'partner')
  await page.getByRole('link', { name: 'Импорт CSV' }).click()
  await page.getByLabel('Содержимое CSV').fill(
    [
      'title;description;format;grade_min;grade_max;municipality;starts_on;professions',
      'Робоквантум;Конструирование и программирование роботов, участие в соревнованиях;кружок;5;11;Екатеринбург;;',
      'Проба без города;Описание достаточно длинное, чтобы пройти проверку длины текста;профпроба;8;11;Атлантида;;',
    ].join('\n'),
  )
  await page.getByRole('button', { name: /Проверить таблицу/ }).click()
  await expect(page.getByLabel('Дубль')).toBeVisible()
  await expect(page.getByText('Неизвестный муниципалитет «Атлантида»')).toBeVisible()
  await expectNoHorizontalScroll(page)
})
