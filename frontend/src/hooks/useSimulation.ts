import { useCallback, useEffect, useRef, useState } from "react";
import { request } from "../lib/api";
import type { Snapshot } from "../lib/types";

export function useSimulation(debug: boolean) {
  const [state, setState] = useState<Snapshot | null>(null);
  const [connected, setConnected] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const busyRef = useRef(false);
  const ingest = useCallback((next: Snapshot) => {
    setState((previous) =>
      previous && previous.revision > next.revision ? previous : next,
    );
  }, []);

  useEffect(() => {
    let closed = false;
    let socket: WebSocket;
    let timer: ReturnType<typeof setTimeout>;
    let attempts = 0;
    let receivedSnapshot = false;
    const connect = () => {
      let firstSnapshot = true;
      socket = new WebSocket(
        `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/simulation?debug=${debug}`,
      );
      socket.onopen = () => {
        if (closed) return;
        attempts = 0;
        setConnected(true);
        setError(null);
      };
      socket.onmessage = (event) => {
        if (closed) return;
        try {
          const envelope = JSON.parse(event.data);
          if (envelope.type === "snapshot") {
            receivedSnapshot = true;
            // A restarted backend has a fresh revision counter. Its first frame
            // replaces the stale session; subsequent frames are ordered.
            if (firstSnapshot) setState(envelope.payload);
            else ingest(envelope.payload);
            firstSnapshot = false;
          }
        } catch {
          setError("The engine sent an unreadable update. Reconnecting…");
          socket.close();
        }
      };
      socket.onclose = () => {
        if (closed) return;
        setConnected(false);
        timer = setTimeout(connect, Math.min(1000 * 2 ** attempts++, 8000));
      };
      socket.onerror = () => socket.close();
    };
    // Reload the authoritative snapshot on every subscription (including debug).
    request(`snapshot?debug=${debug}`)
      .then((next) => {
        if (!closed && !receivedSnapshot) ingest(next);
      })
      .catch((e) => {
        if (!closed) setError(e.message);
      });
    // Defer creation so React's development effect probe can clean up without
    // aborting a WebSocket handshake in flight.
    timer = setTimeout(connect, 0);
    return () => {
      closed = true;
      clearTimeout(timer);
      socket?.close();
    };
  }, [debug, ingest]);

  const command = async (path: string, body: unknown = {}) => {
    if (busyRef.current) return;
    busyRef.current = true;
    setBusy(true);
    setError(null);
    try {
      const next = await request(path, body);
      // Debug subscribers receive truth via their socket; normal command responses never include it.
      if (debug) ingest(await request("snapshot?debug=true"));
      else ingest(next);
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Unable to contact the simulation",
      );
    } finally {
      busyRef.current = false;
      setBusy(false);
    }
  };
  return {
    state,
    connected,
    busy,
    error,
    command,
    clearError: () => setError(null),
  };
}
