import { MapboxOverlay, type MapboxOverlayProps } from '@deck.gl/mapbox'
import { useControl } from 'react-map-gl/maplibre'

// Renders deck.gl layers inside the MapLibre map, sharing its camera, so routes,
// checkpoints and the heatmap pan and zoom with the basemap.
//
// Interleaved: deck.gl draws into MapLibre's own WebGL context instead of a second canvas
// stacked on top. One context is cheaper, and layers can sit *between* basemap layers
// (see `beforeId`), e.g. under the place labels.
export function DeckOverlay(props: MapboxOverlayProps) {
  const overlay = useControl(() => new MapboxOverlay({ ...props, interleaved: true }))
  overlay.setProps(props)
  return null
}
