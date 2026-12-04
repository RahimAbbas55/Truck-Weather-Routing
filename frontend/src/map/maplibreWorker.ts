// MapLibre 6 loads its web worker from a file next to its own bundle. Bundlers move the
// bundle but don't copy that file, so the worker 404s and no tiles render. Importing it
// with `?worker&url` makes Vite build it as a worker and gives us its final URL.
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'

// MapLibre, loaded in its own chunk with the worker URL set before any map is created.
// Pass this to react-map-gl's `mapLib` prop.
export const maplibre = import('maplibre-gl').then((module) => {
  module.setWorkerUrl(workerUrl)
  return module
})
