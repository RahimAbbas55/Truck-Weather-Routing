// Extra layer prop understood by deck.gl's interleaved MapboxOverlay: draw this layer just
// before (under) the basemap layer with this id. deck.gl doesn't add it to the core layer
// types, so layers that use it declare it through their ExtraProps generic.
export type InterleavedProps = { beforeId?: string }
