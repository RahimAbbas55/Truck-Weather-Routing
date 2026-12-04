import { MapboxOverlay, type MapboxOverlayProps } from '@deck.gl/mapbox'
import { useControl } from 'react-map-gl/maplibre'

// Renders deck.gl layers on top of the MapLibre map, sharing its camera, so routes,
// checkpoints and the heatmap pan and zoom with the basemap.
export function DeckOverlay(props: MapboxOverlayProps) {
  const overlay = useControl(() => new MapboxOverlay(props))
  overlay.setProps(props)
  return null
}
