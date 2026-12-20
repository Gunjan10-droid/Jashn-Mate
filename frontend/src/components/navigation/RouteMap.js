"use client";

import { useEffect, useEffectEvent, useRef, useState } from "react";
import { Map, Marker, NavigationControl, LngLatBounds, setWorkerUrl } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import Button from "@/components/ui/Button";

const region = process.env.NEXT_PUBLIC_LOCATION_REGION?.trim() || "ap-south-1";
const key = process.env.NEXT_PUBLIC_LOCATION_MAP_KEY?.trim();
const mapOrigin = /^[a-z0-9-]+$/.test(region) ? "https://maps.geo." + region + ".amazonaws.com" : null;
const dataFor = (line) => ({ type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: line } });

function fitRoute(map, line) {
  const bounds = new LngLatBounds(line[0], line[0]);
  for (const point of line) bounds.extend(point);
  map.fitBounds(bounds, { padding: 42, maxZoom: 16, duration: 0 });
}

function LiveMap({ route, position }) {
  const element = useRef(null);
  const instance = useRef(null);
  const origin = useRef(null);
  const destination = useRef(null);
  const fitted = useRef(false);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState("");
  const initialPoint = useEffectEvent(() => route.line[0]);

  useEffect(() => {
    let map;
    let observer;
    let mounted = true;
    try {
      // MapLibre's package-relative worker discovery is rewritten by Turbopack.
      setWorkerUrl(new URL("maplibre-gl/dist/maplibre-gl-worker.mjs", import.meta.url).href);
      map = new Map({
        container: element.current, center: initialPoint(), zoom: 12,
        style: mapOrigin + "/v2/styles/Standard/descriptor?key=" + encodeURIComponent(key),
        transformRequest: (value) => {
          if (!value.startsWith(mapOrigin + "/")) return { url: value };
          const url = new URL(value);
          url.searchParams.set("key", key);
          return { url: url.href };
        },
      });
      instance.current = map;
      map.addControl(new NavigationControl(), "top-right");
      map.on("load", () => { if (mounted) setReady(true); });
      map.on("error", ({ error: failure }) => {
        if (!mounted) return;
        setError([401, 403].includes(failure?.status) ? "Amazon Location denied map access. Check the map key and this site's referrer."
          : "Part of the Amazon Location map could not load. Route estimates remain available.");
      });
      observer = new ResizeObserver(() => map.resize());
      observer.observe(element.current);
    } catch {
      queueMicrotask(() => { if (mounted) setError("The interactive map requires a browser with WebGL support."); });
    }
    return () => {
      mounted = false;
      observer?.disconnect();
      map?.remove();
      instance.current = null;
      origin.current = null;
      destination.current = null;
      fitted.current = false;
    };
  }, []);

  useEffect(() => {
    const map = instance.current;
    if (!ready || !map) return;
    const source = map.getSource("route");
    if (source) source.setData(dataFor(route.line));
    else {
      map.addSource("route", { type: "geojson", data: dataFor(route.line) });
      map.addLayer({ id: "route", type: "line", source: "route", layout: { "line-cap": "round", "line-join": "round" },
        paint: { "line-color": "#256d57", "line-width": 6 } });
    }
    origin.current ??= new Marker({ color: "#111827" }).setLngLat(route.line[0]).addTo(map);
    destination.current ??= new Marker({ color: "#a97110" }).setLngLat(route.destination).addTo(map);
    destination.current.setLngLat(route.destination);
    if (!fitted.current) {
      fitRoute(map, route.line);
      fitted.current = true;
    }
  }, [ready, route]);

  useEffect(() => {
    if (ready) origin.current?.setLngLat(position ?? route.line[0]);
  }, [ready, position, route]);

  return <div className="grid gap-2">
    <div ref={element} className="h-[clamp(20rem,55vh,36rem)] w-full min-w-0 overflow-hidden rounded-md" aria-label="Interactive route map" />
    {!ready && !error && <p role="status">Loading Amazon Location map…</p>}
    {error && <p role="alert" className="jm-error">{error}</p>}
    {ready && <div><Button onClick={() => {
      const map = instance.current;
      if (!map) return;
      if (position) map.jumpTo({ center: position });
      else fitRoute(map, route.line);
    }}>{position ? "Recenter on my location" : "Fit route to map"}</Button></div>}
  </div>;
}

export default function RouteMap({ route, demo, position }) {
  if (demo) return <p className="jm-muted">Live maps are unavailable in the local workspace.</p>;
  if (!mapOrigin || !key) return <p role="alert" className="jm-error">The route is ready, but the Amazon Location map key or region is missing from this frontend deployment.</p>;
  return <LiveMap route={route} position={position} />;
}
