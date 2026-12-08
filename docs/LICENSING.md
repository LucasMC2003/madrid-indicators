# Licensing of the published data (stage 3)

Status of the reuse terms behind every published artifact (`docs/DATA_PRODUCT.md`). Author decision
(2026-12-02): nothing is published or deployed until the Catastro terms are clarified. This file records the check.

## Catastro (Dirección General del Catastro) — checked 2026-12-02

**Files used:** bulk download (*descarga masiva*) of non-protected data for province 28 from the Sede Electrónica
del Catastro: alphanumeric CAT (urban and rustic) and urban cartography SHP, extracted 17-01-2025.
Protected data (owner, cadastral value) are not in these files.

**Governing text:** *Resolución de 23 de marzo de 2011, de la Dirección General del Catastro, por la que se aprueban
los criterios de acceso, formatos de entrega y condiciones de la licencia-tipo para el acceso al servicio de
descarga masiva de datos y cartografía* (consolidated copy on the Catastro site:
`https://www.catastro.hacienda.gob.es/documentos/normativa/res_230311.pdf`, linked from the CAT and SHP download
help pages). The INSPIRE services (parcels, addresses, buildings) have a licence (v1.0, July 2016,
`https://www.catastro.hacienda.gob.es/webinspire/documentos/Licencia.pdf`) with the same conditions.

What it says (Annex I, *cláusulas generales*):
- The licence is granted **automatically** with each download, after electronic identification and acceptance of
  the clauses (resolution, points Segundo-Cuarto); it lasts 10 years from the last updated download (clauses 13-14)
  and is worldwide (clause 15). No separate authorisation is needed.
- **Allowed:** public use, *including commercial*, of information that has gone through a prior transformation in
  the sense of art. 21 of the Intellectual Property Law, i.e. a modification that yields a different work
  (clause 6; resolution point Séptimo).
- **Not allowed:** public use, sale or dissemination of the original information, and in particular publishing
  the original, untransformed data on the Internet (clauses 5 and 8).
- The transformation must not alter the content or distort its meaning (clause 6), and derived products must not
  be presented as "cartografía catastral", "información catastral" or equivalent terms (clause 7).
- **Attribution (clause 12):** every product must cite the Dirección General del Catastro (the text names the then
  Ministerio de Economía y Hacienda; today Ministerio de Hacienda) **and the date on which the data were accessed**.
- The DGC is not liable for derived products; the licensee answers third-party claims (clause 21; point Séptimo).

**The Sede *aviso legal*** ("private use", "express authorisation" for public communication) covers the contents
of the Sede web pages in general. For the bulk download, the specific licence-tipo above applies (the download
help pages link to it as the legal basis). This is our reading, not a statement from the DGC.

**Assessment for this project:** compliant, provided that:
1. Only transformed aggregates are published: indicators per section, ZBS and municipality, and modelled population
   on a 250 m grid, rounded and banded (ADR-0009). No parcel geometry, no CAT records, no parcel-level values. This
   is already enforced by ADR-0009 and `docs/DATA_PRODUCT.md` ("Never published").
2. No layer, download or page title calls the product "cartografía/información catastral". Methodology text may
   describe the source ("parcelas catastrales"). Checked in `web/src` on 2026-12-02.
3. The credit names the DGC and the access date. **Pending:** the date on which the author downloaded the files
   (the file names carry the extraction date, 17-01-2025, which may differ from the access date).

**The source repository** (public since 2026-12-09) follows the same rule. It contains no Catastro record,
parcel geometry or parcel-level value:
- `tests/fixtures/raw/28035U_sample.CAT` and the Carabaña `PARCELA` ZIP keep the CAT layout, areas, uses and years of
  three parcels, but their cadastral references, addresses, property ids and coordinates are synthetic, and the
  parcels are squares of the same area.
- The Carabaña parcel-level fixtures (legacy dasymetric nodes and the K-means/SCHAC2 golden masters) live outside the
  repository, in `<data>/fixtures-private/carabana`. Tests that need them are marked `private` and skipped when the
  folder is missing.
- The git history was rewritten on 2026-12-09 to remove the earlier real versions of those files.

**Residual doubt:** whether population estimates per 250 m cell count as a "transformation" is our
interpretation (they combine Catastro dwellings with INE census counts, are rounded and banded, and no Catastro
attribute is recoverable). The author may confirm with the DGC using the draft below. It is optional under the
licence, but it removes the doubt before publication.

### Draft query to the DGC (Spanish; the author sends it, if he chooses to)
Channel: Sede Electrónica del Catastro → "Contáctenos" (`https://www.catastro.hacienda.gob.es/ayuda/EnsConInfCont.html`)
or the Registro Electrónico General addressed to the Dirección General del Catastro.

> **Asunto:** Consulta sobre la publicación de indicadores agregados elaborados a partir de la descarga masiva
>
> Me llamo Lucas Monzón Castaño y soy autor de un Trabajo Fin de Grado sobre accesibilidad hospitalaria en la
> Comunidad de Madrid. Descargué los ficheros CAT (urbana y rústica) y la cartografía urbana en formato Shapefile
> de la provincia de Madrid mediante el servicio de descarga masiva de la Sede Electrónica, con la licencia-tipo de
> la Resolución de 23 de marzo de 2011.
>
> Quiero publicar en un sitio web gratuito y sin ánimo de lucro (proyecto personal) estos resultados:
> - indicadores de accesibilidad a hospitales por sección censal, zona básica de salud y municipio;
> - una estimación de población por cuadrícula de 250 m, redondeada a múltiplos de 5, agrupada en tramos y con
>   supresión de celdas de menos de 10 habitantes o 3 viviendas.
>
> No publicaré geometrías de parcela, registros de los ficheros CAT ni ningún valor por parcela o inmueble. Los
> resultados no se presentarán como "información catastral" ni como "cartografía catastral". Citaré como fuente a
> la Dirección General del Catastro (Ministerio de Hacienda), con la fecha de acceso a los datos.
>
> Les agradecería que me confirmaran que esta publicación se ajusta a los apartados 6, 7 y 12 de las cláusulas
> generales del anexo I de dicha Resolución. Si no fuera así, les ruego que me indiquen cómo solicitar la
> autorización correspondiente.
>
> Un saludo,
> Lucas Monzón Castaño
> 353291005+LucasMC2003@users.noreply.github.com

## Other sources (checked by the T6 content step, 2026-12-02)
| Source | Terms | Credit used |
|---|---|---|
| INE (Censo 2021) | INE legal notice (page unreachable on 2026-12-02; re-check before release) | "Fuente: INE. Censo de Población y Viviendas 2021." |
| Comunidad de Madrid (boundaries, Nomecalles, ZBS) | CC BY 4.0; credit "Fuente de los datos: Comunidad de Madrid" plus date | see `engine.export.metadata.ATTRIBUTIONS` |
| Ministerio de Sanidad (CNH) | reuse citing source and date, meaning not altered | "Ministerio de Sanidad, Catálogo Nacional de Hospitales 2025 (datos a 31-12-2024)…" |
| OpenStreetMap via Protomaps basemap | ODbL 1.0 (produced work) | "© OpenStreetMap contributors, Protomaps." |
| Noto Sans glyphs (basemap labels) | SIL Open Font License 1.1 (self-hosted PBF glyph ranges) | none required on the map; listed in `docs/DATA_PRODUCT.md` |
