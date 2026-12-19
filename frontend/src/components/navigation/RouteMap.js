"use client";

import { useEffect, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";

const emptyStyle = {
  version: 8, sources: {}, layers: [{ id: "background", type: "background", paint: { "background-color": "#e7eee8" } }],
};

export default function RouteMap({ route, demo, position }) {
  const element = useRef(null);
  const marker = useRef(null);
  const instance = useRef(null);
  const [error, setError] = useState("");
  const region = process.env.NEXT_PUBLIC_LOCATION_REGION;
  const key = process.env.NEXT_PUBLIC_LOCATION_MAP_KEY;
  const host = region && /^[a-z0-9-]+$/.test(region) ? "maps.geo." + region + ".amazonaws.com" : null;
  const liveStyle = Boolean(!demo && host && key);

  useEffect(() => {
    let map;
    try {
      map = new maplibregl.Map({
        container: element.current, center: route.line[0], zoom: 12,
        style: liveStyle ? "https://" + host + "/v2/styles/Standard/descriptor?key=" + encodeURIComponent(key) : emptyStyle,
        transformRequest: (value) => {
          if (!liveStyle || !value.startsWith("https://" + host + "/")) return { url: value };
          const url = new URL(value);
          url.searchParams.set("key", key);
          return { url: url.href };
        },
      });
    } catch {
      queueMicrotask(() => setError("The interactive route map could not open in this browser."));
      return;
    }
    instance.current = map;
    map.addControl(new maplibregl.NavigationControl(), "top-right");
    map.on("error", () => setError("Part of the map could not load. Route estimates remain available."));
    map.on("load", () => {
      map.addSource("route", { type: "geojson", data: {
        type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: route.line },
      } });
      map.addLayer({ id: "route", type: "line", source: "route", paint: { "line-color": "#256d57", "line-width": 5 } });
      const bounds = new maplibregl.LngLatBounds(route.line[0], route.line[0]);
      route.line.forEach((point) => bounds.extend(point));
      map.fitBounds(bounds, { padding: 35, maxZoom: 16, duration: 0 });
      marker.current = new maplibregl.Marker({ color: "#111827" }).setLngLat(route.line[0]).addTo(map);
      new maplibregl.Marker({ color: "#a97110" }).setLngLat(route.destination).addTo(map);
    });
    return () => { marker.current = null; instance.current = null; map.remove(); };
  }, [route, liveStyle, host, key]);

  useEffect(() => {
    if (position) marker.current?.setLngLat(position);
  }, [position]);

  return <div>
    <div ref={element} className="h-72 w-full rounded-md" aria-label="Route map" />
    {demo ? <p className="jm-muted mt-2">Development demonstration. This line is simulated.</p>
      : !liveStyle && <p className="jm-muted mt-2">Route geometry only. Map tiles require a restricted Amazon Location key.</p>}
    {error && <p role="alert" className="jm-muted">{error}</p>}
  </div>;
}
