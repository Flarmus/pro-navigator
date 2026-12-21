import { useLayoutEffect } from 'react'
import { useLocation, useNavigationType } from 'react-router-dom'

/**
 * При переходе на другую страницу открываем её сверху.
 * BrowserRouter сам прокрутку не сбрасывает, и после кнопки внизу главной
 * страница входа открывалась прокрученной вниз. Кнопку «Назад» (POP)
 * не трогаем — там браузер возвращает прежнее место сам.
 */
export default function ScrollToTop() {
  const { pathname } = useLocation()
  const navigationType = useNavigationType()

  useLayoutEffect(() => {
    if (navigationType !== 'POP') window.scrollTo({ top: 0, left: 0, behavior: 'instant' })
  }, [pathname, navigationType])

  return null
}
