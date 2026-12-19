import { useEffect, useRef, useState } from 'react'

const TILE_WIDTH = 400
const TILE_HEIGHT = 270

function StockPriceTile() {
  const wrapperRef = useRef<HTMLDivElement>(null)
  const container = useRef<HTMLDivElement>(null)
  const [availableWidth, setAvailableWidth] = useState(TILE_WIDTH)

  useEffect(() => {
    const wrapper = wrapperRef.current
    if (!wrapper) {
      return
    }

    const updateWidth = () => {
      const next = Math.max(240, Math.floor(wrapper.clientWidth))
      setAvailableWidth((prev) => (prev === next ? prev : next))
    }

    updateWidth()
    const observer = new ResizeObserver(updateWidth)
    observer.observe(wrapper)
    return () => observer.disconnect()
  }, [])

  useEffect(() => {
    if (container.current) {
      container.current.innerHTML = ''
    }

    const script = document.createElement('script')
    script.src = 'https://s3.tradingview.com/external-embedding/embed-widget-symbol-info.js'
    script.type = 'text/javascript'
    script.async = true
    script.innerHTML = JSON.stringify({
      symbol: 'NASDAQ:TSLA',
      width: TILE_WIDTH,
      locale: 'en',
      colorTheme: 'dark',
      isTransparent: false,
    })

    if (container.current) {
      container.current.appendChild(script)
    }

    return () => {
      if (container.current) {
        container.current.innerHTML = ''
      }
    }
  }, [])

  const scale = Math.min(1, availableWidth / TILE_WIDTH)

  return (
    <div
      ref={wrapperRef}
      className="stock-price-tile mx-auto w-full max-w-[400px] bg-gray-800 rounded-lg border border-gray-700 overflow-hidden"
    >
      <div
        className="tradingview-widget-container stock-price-tile__widget"
        style={{ width: '100%', height: `${TILE_HEIGHT * scale}px` }}
      >
        <div
          ref={container}
          className="tradingview-widget-container__widget"
          style={{
            width: `${TILE_WIDTH}px`,
            height: `${TILE_HEIGHT}px`,
            transform: `scale(${scale})`,
            transformOrigin: 'top left',
          }}
        />
      </div>
    </div>
  )
}

export default StockPriceTile
