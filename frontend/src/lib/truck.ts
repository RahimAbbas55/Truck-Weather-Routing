// Where the truck is on a route at a given time, interpolated between checkpoint ETAs.
// Lets the forecast slider show the truck moving through the weather.

import type { LngLat, RouteOption } from '../types'

export type TruckStatus = 'not-departed' | 'en-route' | 'arrived'

export interface TruckState {
  position: LngLat
  mile: number
  status: TruckStatus
}

export function truckAt(route: RouteOption, timeMs: number): TruckState {
  const checkpoints = route.checkpoints
  const times = checkpoints.map((checkpoint) => Date.parse(checkpoint.eta))
  const first = checkpoints[0]
  const last = checkpoints[checkpoints.length - 1]

  if (timeMs < times[0]) return { position: first.position, mile: 0, status: 'not-departed' }
  if (timeMs >= times[times.length - 1])
    return { position: last.position, mile: last.mile, status: 'arrived' }

  let index = 0
  while (times[index + 1] <= timeMs) index += 1
  const from = checkpoints[index]
  const to = checkpoints[index + 1]
  const span = times[index + 1] - times[index]
  const fraction = span > 0 ? (timeMs - times[index]) / span : 0

  return {
    position: [
      from.position[0] + (to.position[0] - from.position[0]) * fraction,
      from.position[1] + (to.position[1] - from.position[1]) * fraction,
    ],
    mile: from.mile + (to.mile - from.mile) * fraction,
    status: 'en-route',
  }
}
