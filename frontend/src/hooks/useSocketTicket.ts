"use client";

import { useEffect, useState } from "react";
import { isAxiosError } from "axios";
import { obtenerSocketTicketAPI } from "@/lib/api";
import { haySesionProbable, obtenerToken } from "@/lib/sesion";

const REINTENTO_MS = 2000;

/** Sin red no hay respuesta, y un 5xx es la API caída o en mantenimiento. */
function contestoElServidor(error: unknown): boolean {
  const estado = isAxiosError(error) ? error.response?.status : undefined;
  return estado !== undefined && estado < 500;
}

/**
 * Credencial para abrir el Socket.IO del tatami.
 *
 * El socket manda su token en el payload `auth`, así que necesita un valor
 * legible desde JavaScript — y la sesión ahora vive en una cookie httpOnly que
 * no lo es. Se pide entonces un "ticket" al backend (token de 12 h, ver
 * `/api/auth/socket-ticket`), que se queda en memoria.
 *
 * Tres valores, y la diferencia importa desde el 25 sep 2026:
 *
 *  · `undefined` — todavía se está averiguando. Un juez NO conecta aún: el
 *    servidor ya no deja puntuar sin identidad (`_motivo_para_no_puntuar`), y
 *    conectar sin ticket para reconectar un instante después le enseñaba
 *    «rol no disponible» antes de su tatami. Si el servidor no contesta se
 *    sigue aquí, pidiéndolo: dar ese silencio por un `null` echaba del tatami,
 *    al volver la conexión, a quien había recargado durante el corte.
 *  · `null` — no hay credencial. Es lo normal en la pantalla pública, que
 *    conecta sin identidad y solo mira. Un juez con `null` conecta igual y el
 *    servidor le dice por qué no puede (sesión caducada: volver a escanear).
 *  · el ticket.
 */
export function useSocketTicket(): string | null | undefined {
  const [ticket, setTicket] = useState<string | null | undefined>(undefined);

  useEffect(() => {
    let cancelado = false;
    let reintento: ReturnType<typeof setTimeout> | undefined;
    const poner = (valor: string | null) => {
      if (!cancelado) setTicket(valor);
    };
    const pedir = () => {
      obtenerSocketTicketAPI()
        .then(poner)
        .catch((error) => {
          // Sin ticket el servidor dirá por qué (ver arriba), en vez de dejar
          // la pantalla esperando para siempre.
          if (contestoElServidor(error)) poner(null);
          else if (!cancelado) reintento = setTimeout(pedir, REINTENTO_MS);
        });
    };

    // Recién iniciada la sesión el token ya está en memoria: no hace falta
    // pedir nada. Al recargar se ha perdido, y ahí sí se pide.
    const enMemoria = obtenerToken();
    if (enMemoria) {
      queueMicrotask(() => poner(enMemoria));
    } else if (!haySesionProbable()) {
      queueMicrotask(() => poner(null));
    } else {
      pedir();
    }

    return () => {
      cancelado = true;
      clearTimeout(reintento);
    };
  }, []);

  return ticket;
}
