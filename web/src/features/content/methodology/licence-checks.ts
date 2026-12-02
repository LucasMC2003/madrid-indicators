/**
 * Publisher terms pages checked by hand for each attribution source (stage 3 T6, 2026-12-02).
 * A check without ``verified`` is shown as "pendiente de verificar": the page could not be read or does not
 * state the licence of the dataset used. Update the date and finding whenever a page is checked again.
 */
export interface LicenceCheck {
  url: string;
  checked: string;
  verified: boolean;
  finding: string;
}

const CHECKED = "2026-12-02";

export const LICENCE_CHECKS: Record<string, readonly LicenceCheck[]> = {
  INE: [
    {
      url: "https://www.ine.es/aviso_legal",
      checked: CHECKED,
      verified: false,
      finding: "La página no respondió al consultarla.",
    },
  ],
  Catastro: [
    {
      url: "https://www.catastro.hacienda.gob.es/ayuda/avisolegal.htm",
      checked: CHECKED,
      verified: false,
      finding:
        "El aviso legal general exige citar la fuente y no alterar los contenidos, pero no recoge la licencia de la descarga masiva de datos.",
    },
  ],
  "Comunidad de Madrid": [
    {
      url: "https://www.comunidad.madrid/datos-abiertos/reutiliza-datos-abiertos-comunidad-madrid",
      checked: CHECKED,
      verified: true,
      finding:
        "CC BY 4.0 para la mayoría de conjuntos: citar «Fuente de los datos: Comunidad de Madrid», no alterar el sentido y se recomienda indicar la fecha de la última actualización.",
    },
    {
      url: "https://datos.comunidad.madrid/dataset/covid19_tia_zonas_basicas_salud",
      checked: CHECKED,
      verified: true,
      finding: "Límites de las ZBS: CC BY 4.0; pide indicar la fecha de acceso a los datos.",
    },
  ],
  "Ministerio de Sanidad": [
    {
      url: "https://www.sanidad.gob.es/avisoLegal/home.htm",
      checked: CHECKED,
      verified: true,
      finding:
        "Reutilización permitida, también comercial: citar la fuente, indicar la fecha de la última actualización y no desnaturalizar la información.",
    },
  ],
  OpenStreetMap: [
    {
      url: "https://www.openstreetmap.org/copyright",
      checked: CHECKED,
      verified: true,
      finding: "ODbL 1.0: reconocer a OpenStreetMap y dejar claro que los datos están bajo ODbL, con enlace a esta página.",
    },
    {
      url: "https://docs.protomaps.com/basemaps/downloads",
      checked: CHECKED,
      verified: true,
      finding: "El mapa base de Protomaps es una obra derivada (Produced Work) bajo ODbL; exige la atribución a OpenStreetMap.",
    },
  ],
};

export function licenceChecks(source: string): readonly LicenceCheck[] {
  return LICENCE_CHECKS[source] ?? [];
}

export function displayUrl(url: string): string {
  return url.replace(/^https?:\/\//, "");
}
