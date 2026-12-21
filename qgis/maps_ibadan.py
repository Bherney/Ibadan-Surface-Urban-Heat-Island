# Thematic maps for the Ibadan SUHI paper, one layout per map, same style as Fig. 1 (PyQGIS 4.x).
# Run in the QGIS Python console after fig1_ibadan.py:
#   MAPS_SCRIPT = r'<this file>'; exec(open(MAPS_SCRIPT, encoding='utf-8').read())
import os, traceback
import numpy as np
from osgeo import gdal
from qgis.core import *
from qgis.PyQt.QtGui import QColor, QFont
from qgis.PyQt.QtCore import Qt, QSizeF

BASE = os.path.dirname(os.path.dirname(os.path.abspath(MAPS_SCRIPT))) if 'MAPS_SCRIPT' in globals() else r'.'
GP = os.path.join(BASE, 'qgis', 'maps.gpkg'); GP0 = os.path.join(BASE, 'data', 'vector', 'ibadan.gpkg')
MP = os.path.join(BASE, 'data', 'maps'); OUT = os.path.join(BASE, 'figures', 'maps'); os.makedirs(OUT, exist_ok=True)
FONT = 'Arial'
ONLY = globals().get('MAPS_ONLY')  # optional set of map ids

def en(p):
    import qgis.core as qc
    o = qc
    for part in p.split('.'): o = getattr(o, part)
    return o

P = QgsProject.instance()
UTM = QgsCoordinateReferenceSystem('EPSG:32631'); WGS = QgsCoordinateReferenceSystem('EPSG:4326')
root = P.layerTreeRoot()

# copy the vector layers these maps use into their own GeoPackage (keeps SQLite connections apart from Fig. 1's)
if not os.path.exists(GP):
    for i, n in enumerate(['lga', 'urban_extent', 'study_area', 'core_5lga_old', 'wards_gi', 'labels']):
        ds = gdal.VectorTranslate(GP, GP0, layers=[n], accessMode=None if i == 0 else 'update', format='GPKG'); ds = None

def tfmt(size, color='#222222', bold=False, italic=False, buf=0.0):
    f = QgsTextFormat(); q = QFont(FONT); q.setBold(bold); q.setItalic(italic); f.setFont(q); f.setSize(size); f.setColor(QColor(color))
    if buf:
        b = QgsTextBufferSettings(); b.setEnabled(True); b.setSize(buf); b.setColor(QColor(255, 255, 255, 235)); f.setBuffer(b)
    return f

def V(name, title, subset=None):
    L = QgsVectorLayer(f'{GP}|layername={name}', title, 'ogr')
    if not L.isValid(): raise RuntimeError('invalid ' + name)
    if subset: L.setSubsetString(subset)
    P.addMapLayer(L, False); return L

def R(fn, title):
    L = QgsRasterLayer(os.path.join(MP, fn), title)
    if not L.isValid(): raise RuntimeError('invalid ' + fn)
    P.addMapLayer(L, False); return L

def fill(L, color='0,0,0,0', outline='#000000', width=0.3, ostyle='solid'):
    L.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({'color': color, 'outline_color': outline, 'outline_width': str(width), 'outline_style': ostyle}))); return L

def label(L, expr, fmt, placement='OrderedPositionsAroundPoint', dist=0.8, priority=8, display_all=False):
    s = QgsPalLayerSettings(); s.fieldName = expr; s.isExpression = True; s.setFormat(fmt)
    s.placement = en(f'Qgis.LabelPlacement.{placement}'); s.dist = dist; s.priority = priority; s.displayAll = display_all
    L.setLabeling(QgsVectorLayerSimpleLabeling(s)); L.setLabelsEnabled(True)

def pct(fn, lo=2, hi=98):
    a = gdal.Open(os.path.join(MP, fn)).ReadAsArray().astype('float64'); a = a[(a != -9999) & np.isfinite(a)]
    return float(np.percentile(a, lo)), float(np.percentile(a, hi))

def pseudo(L, ramp, vmin, vmax, invert=False, decimals=1, suffix=''):
    cr = QgsStyle.defaultStyle().colorRamp(ramp)
    if invert: cr.invert()
    sh = QgsColorRampShader(vmin, vmax, cr, en('Qgis.ShaderInterpolationMethod.Linear')); sh.classifyColorRamp(11, -1, QgsRectangle(), None)
    ls = QgsColorRampLegendNodeSettings(); ls.setDirection(QgsColorRampLegendNodeSettings.Direction.MinimumToMaximum)
    nf = QgsBasicNumericFormat(); nf.setNumberDecimalPlaces(decimals); nf.setShowTrailingZeros(True); ls.setNumericFormat(nf); ls.setSuffix(suffix)
    sh.setLegendSettings(ls)
    rs = QgsRasterShader(); rs.setRasterShaderFunction(sh)
    r = QgsSingleBandPseudoColorRenderer(L.dataProvider(), 1, rs); r.setClassificationMin(vmin); r.setClassificationMax(vmax); L.setRenderer(r); return L

def paletted(L, table):
    L.setRenderer(QgsPalettedRasterRenderer(L.dataProvider(), 1, [QgsPalettedRasterRenderer.Class(v, QColor(c), lab) for v, (lab, c) in table.items()])); return L

LULC = {7: ('Built area', '#d7301f'), 5: ('Crops', '#f5a53c'), 11: ('Rangeland', '#e2cd8c'), 2: ('Trees', '#2f7a34'), 1: ('Water', '#4182cd'), 4: ('Flooded vegetation', '#78bebe')}
GI = {3: ('Hot spot (99 % confidence)', '#b2182b'), 2: ('Hot spot (95 % confidence)', '#ef8a62'), 1: ('Hot spot (90 % confidence)', '#fddbc7'),
      0: ('Not significant', '#ededed'), -1: ('Cold spot (90 % confidence)', '#d1e5f0'), -2: ('Cold spot (95 % confidence)', '#67a9cf'), -3: ('Cold spot (99 % confidence)', '#2166ac')}

def clear_group(name):
    g = root.findGroup(name)
    if g:
        ids = [n.layerId() for n in g.findLayers()]; root.removeChildNode(g); P.removeMapLayers(ids)
    return root.addGroup(name)

def overlays(g, urban_col='#000000', towns_on=True):
    """Common reference layers: LGA boundaries, urban extent, study area, towns."""
    lga = fill(V('lga', 'LGA boundary'), outline='#5a5a5a', width=0.25, ostyle='dash')
    urb = fill(V('urban_extent', 'Urban extent'), outline=urban_col, width=0.6)
    sa = fill(V('study_area', 'Study area boundary'), outline='#000000', width=0.6, ostyle='dash')
    lst = [urb, sa, lga]
    if towns_on:
        t = V('labels', 'Town', "tier IN ('town','both')")
        t.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({'name': 'circle', 'color': '#111111', 'outline_color': '#ffffff', 'outline_width': '0.35', 'size': '1.8'})))
        label(t, '"FULL_NAME"', tfmt(7, '#111111', buf=0.8), dist=0.7)
        lst = [t] + lst
    for L in lst: g.addLayer(L)
    return lst

def layout(name, title, map_layers, legend_layers, extent, grid_iv=0.1, note='', ramp_layer=None, patch_names=None):
    lm = P.layoutManager(); old = lm.layoutByName(name)
    if old: lm.removeLayout(old)
    lay = QgsPrintLayout(P); lay.initializeDefaults(); lay.setName(name); lm.addLayout(lay)
    lay.pageCollection().page(0).setPageSize(QgsLayoutSize(260, 200))
    m = QgsLayoutItemMap(lay); m.attemptMove(QgsLayoutPoint(12, 8)); m.attemptResize(QgsLayoutSize(174, 182))
    m.setCrs(UTM); m.setLayers(map_layers); m.setKeepLayerSet(True)
    c = extent.center(); h = extent.height() * 1.04; w = h * 174 / 182
    if w < extent.width() * 1.04: w = extent.width() * 1.04; h = w * 182 / 174
    m.zoomToExtent(QgsRectangle(c.x() - w/2, c.y() - h/2, c.x() + w/2, c.y() + h/2))
    m.setFrameEnabled(True); m.setFrameStrokeWidth(QgsLayoutMeasurement(0.4)); m.setBackgroundColor(QColor('#ffffff'))
    g = QgsLayoutItemMapGrid('Graticule', m); m.grids().addGrid(g)
    g.setCrs(WGS); g.setIntervalX(grid_iv); g.setIntervalY(grid_iv)
    g.setStyle(en('Qgis.MapGridStyle.Lines')); g.setGridLineColor(QColor(120, 120, 120, 60)); g.setGridLineWidth(0.12)
    g.setFrameStyle(en('Qgis.MapGridFrameStyle.ExteriorTicks')); g.setFrameWidth(1.5); g.setFramePenSize(0.25)
    g.setAnnotationEnabled(True); g.setAnnotationFormat(en('Qgis.MapGridAnnotationFormat.DegreeMinute')); g.setAnnotationPrecision(0)
    g.setAnnotationTextFormat(tfmt(7, '#333333')); g.setAnnotationFrameDistance(0.8)
    for side in ['Left', 'Right', 'Top', 'Bottom']:
        bs = en(f'Qgis.MapGridBorderSide.{side}')
        g.setAnnotationPosition(en('Qgis.MapGridAnnotationPosition.OutsideMapFrame'), bs)
        g.setAnnotationDirection(en('Qgis.MapGridAnnotationDirection.Vertical' if side in ('Left', 'Right') else 'Qgis.MapGridAnnotationDirection.Horizontal'), bs)
        g.setAnnotationDisplay(en('Qgis.MapGridComponentVisibility.ShowAll'), bs)
    lay.addLayoutItem(m)
    na = QgsLayoutItemPicture(lay); na.setPicturePath(':/images/north_arrows/layout_default_north_arrow.svg')
    na.attemptMove(QgsLayoutPoint(172, 11)); na.attemptResize(QgsLayoutSize(9, 13)); lay.addLayoutItem(na)
    sb = QgsLayoutItemScaleBar(lay); sb.setStyle('Single Box'); sb.setLinkedMap(m)
    sb.setUnits(en('Qgis.DistanceUnit.Kilometers')); sb.setUnitLabel('km')
    km = w / 1000; seg = 5 if km > 30 else (1 if km < 12 else 2)
    sb.setUnitsPerSegment(seg); sb.setNumberOfSegments(4); sb.setNumberOfSegmentsLeft(0); sb.setHeight(1.8)
    sb.setTextFormat(tfmt(7, '#222222', buf=0.8)); sb.setBackgroundEnabled(False)
    sb.attemptMove(QgsLayoutPoint(16, 180)); lay.addLayoutItem(sb); sb.refresh()
    t = QgsLayoutItemLabel(lay); t.setText(title); t.setTextFormat(tfmt(10, '#222222', bold=True))
    t.attemptMove(QgsLayoutPoint(196, 8)); t.attemptResize(QgsLayoutSize(60, 14)); lay.addLayoutItem(t)
    lg = QgsLayoutItemLegend(lay); lg.setLinkedMap(m)
    lg.setSyncMode(Qgis.LegendSyncMode.Manual) if hasattr(lg, 'setSyncMode') else lg.setAutoUpdateModel(False)
    rg = lg.model().rootGroup(); rg.removeAllChildren()
    for L in legend_layers:
        n = rg.addLayer(L)
        nodes = lg.model().layerLegendNodes(n)
        keep = [i for i, nd in enumerate(nodes) if not str(nd.data(Qt.ItemDataRole.DisplayRole) or '').startswith('Band ')]
        if len(keep) < len(nodes): QgsMapLayerLegendUtils.setLegendNodeOrder(n, keep)
        if L is ramp_layer:
            n.setPatchSize(QSizeF(7, 55))
            for i in range(len(lg.model().layerLegendNodes(n))): QgsMapLayerLegendUtils.setLegendNodeSymbolSize(n, i, QSizeF(7, 55))
        if isinstance(L, QgsVectorLayer) and isinstance(L.renderer(), QgsSingleSymbolRenderer):
            QgsLegendRenderer.setNodeLegendStyle(n, en('Qgis.LegendComponent.Hidden'))
            QgsMapLayerLegendUtils.setLegendNodeUserLabel(n, 0, (patch_names or {}).get(L.id(), L.name()))
        elif L is ramp_layer:
            QgsLegendRenderer.setNodeLegendStyle(n, en('Qgis.LegendComponent.Hidden'))
        else:
            QgsLegendRenderer.setNodeLegendStyle(n, en('Qgis.LegendComponent.Hidden'))
        lg.model().refreshLayerLegend(n)
    lg.setTitle('')
    for comp, sz, b in [('Title', 9, True), ('Subgroup', 8, True), ('SymbolLabel', 8, False)]:
        st = lg.style(en(f'Qgis.LegendComponent.{comp}')); st.setTextFormat(tfmt(sz, '#222222', bold=b)); lg.setStyle(en(f'Qgis.LegendComponent.{comp}'), st)
    for comp, top in [('Symbol', 2.2), ('SymbolLabel', 2.2)]:
        st = lg.style(en(f'Qgis.LegendComponent.{comp}')); st.setMargin(QgsLegendStyle.Side.Top, top); lg.setStyle(en(f'Qgis.LegendComponent.{comp}'), st)
    lg.setSymbolWidth(7); lg.setSymbolHeight(3.6)
    lg.attemptMove(QgsLayoutPoint(196, 22)); lg.setFrameEnabled(False); lay.addLayoutItem(lg); lg.updateLegend(); lg.adjustBoxSize(); lg.refresh()
    src = QgsLayoutItemLabel(lay); src.setText(note + ('\n' if note else '') + 'CRS: WGS 84 / UTM zone 31N.')
    src.setTextFormat(tfmt(5.8, '#555555')); src.attemptMove(QgsLayoutPoint(196, 170)); src.attemptResize(QgsLayoutSize(60, 24)); lay.addLayoutItem(src)
    ex = QgsLayoutExporter(lay)
    for ext in ('.png', '.pdf'):
        f = os.path.join(OUT, name + ext)
        if os.path.exists(f): os.remove(f)
    s = QgsLayoutExporter.ImageExportSettings(); s.dpi = 300
    r1 = ex.exportToImage(os.path.join(OUT, name + '.png'), s)
    p = QgsLayoutExporter.PdfExportSettings(); p.rasterizeWholeImage = False
    r2 = ex.exportToPdf(os.path.join(OUT, name + '.pdf'), p)
    print('exported', name, r1, r2)
    return lay

def want(k): return ONLY is None or k in ONLY

try:
    ref = V('study_area', 'Study area (extent ref)'); STUDY = ref.extent(); P.removeMapLayer(ref.id())
    LS = 'Landsat 8/9 Collection 2 Level-2 dry-season median (Dec 2024 \u2013 Feb 2025), 90 m.'
    specs = []
    if want('lst'):
        g = clear_group('Map: LST'); ov = overlays(g, '#000000')
        lo, hi = pct('lst.tif'); L = pseudo(R('lst.tif', 'LST'), 'RdYlBu', np.floor(lo), np.ceil(hi), invert=True, decimals=0, suffix=' \u00b0C'); g.addLayer(L)
        layout('Map2_LST', 'Land surface temperature (\u00b0C)', ov + [L], [L] + ov, STUDY, note=LS, ramp_layer=L)
    if want('ndvi'):
        g = clear_group('Map: NDVI'); ov = overlays(g, '#000000')
        lo, hi = pct('ndvi.tif'); L = pseudo(R('ndvi.tif', 'NDVI'), 'RdYlGn', round(lo, 1), round(hi, 1), decimals=1); g.addLayer(L)
        layout('Map3_NDVI', 'Normalised Difference Vegetation Index (NDVI)', ov + [L], [L] + ov, STUDY, note=LS, ramp_layer=L)
    if want('lulc'):
        g = clear_group('Map: Land cover'); ov = overlays(g, '#000000')
        L = paletted(R('lulc_io_int.tif', 'Land cover'), LULC); g.addLayer(L)
        layout('Map4_LandCover', 'Land use / land cover (Impact Observatory 2023)', ov + [L], [L] + ov, STUDY, note='Impact Observatory 10 m annual LULC v02, 2023, aggregated to the 30 m grid.')
    if want('dem'):
        g = clear_group('Map: Elevation'); ov = overlays(g, '#000000')
        lo, hi = pct('dem.tif'); L = pseudo(R('dem.tif', 'Elevation'), 'Viridis', round(lo, -1), round(hi, -1), decimals=0, suffix=' m'); g.addLayer(L)
        layout('Map5_Elevation', 'Elevation (m above sea level)', ov + [L], [L] + ov, STUDY, note='Copernicus DEM GLO-30.', ramp_layer=L)
    if want('gi_lst'):
        g = clear_group('Map: Gi* LST'); ov = overlays(g, '#000000')
        L = paletted(R('gi_bin_lst_int.tif', 'Gi* LST'), GI); g.addLayer(L)
        layout('Map6_HotSpots_LST', 'Hot and cold spots of LST (Getis\u2013Ord Gi*)', ov + [L], [L] + ov, STUDY,
               note='Gi* on 90 m LST; fixed distance band 130 m (each cell and its 8 neighbours); Benjamini\u2013Hochberg FDR correction.')
    if want('resid'):
        g = clear_group('Map: Residual LST'); ov = overlays(g, '#000000')
        L = pseudo(R('lst_resid.tif', 'Residual LST'), 'RdBu', -4, 4, invert=True, decimals=0, suffix=' \u00b0C'); g.addLayer(L)
        layout('Map7_Residual_LST', 'Residual LST: observed minus predicted from NDVI, NDBI, built fraction and elevation (\u00b0C)', ov + [L], [L] + ov, STUDY,
               note='Positive values: hotter than expected from surface cover and elevation.', ramp_layer=L)
    if want('gi_resid'):
        g = clear_group('Map: Gi* residual'); ov = overlays(g, '#000000')
        L = paletted(R('gi_bin_resid_int.tif', 'Gi* residual'), GI); g.addLayer(L)
        layout('Map8_HotSpots_Residual', 'Hot and cold spots of residual LST (Getis\u2013Ord Gi*)', ov + [L], [L] + ov, STUDY,
               note='Gi* on 90 m residual LST; fixed distance band 130 m (each cell and its 8 neighbours); Benjamini\u2013Hochberg FDR correction.')
    if want('wards'):
        g = clear_group('Map: Ward Gi*')
        core = fill(V('core_5lga_old', 'Five inner-city LGAs'), outline='#000000', width=0.6, ostyle='dot')
        urb = fill(V('urban_extent', 'Urban extent'), outline='#000000', width=0.6)
        w = V('wards_gi', 'Ward Gi* (residual LST)')
        w.setRenderer(QgsCategorizedSymbolRenderer('gi_bin_resid_mean', [QgsRendererCategory(v, QgsFillSymbol.createSimple(
            {'color': c, 'outline_color': '#6a6a6a', 'outline_width': '0.2'}), lab) for v, (lab, c) in GI.items() if v in (3, 2, 1, 0, -1, -2, -3)]))
        wl = V('wards_gi', 'Ward labels', 'gi_bin_resid_mean >= 2')
        wl.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({'color': '0,0,0,0', 'outline_style': 'no'})))
        label(wl, '"label_name"', tfmt(6.5, '#111111', buf=0.8), 'Horizontal', 0, 9)
        for L in [wl, core, urb, w]: g.addLayer(L)
        e = core.extent(); e.grow(2500)
        layout('Map9_Ward_HotSpots_Residual', 'Ward-level hot and cold spots of residual LST (Getis\u2013Ord Gi*)', [wl, core, urb, w], [w, core, urb], e, grid_iv=0.05,
               note='Mean residual LST per ward (n = 123); queen contiguity weights, FDR correction. Labels: wards in the 95 % and 99 % hot-spot classes.')
    if want('nclear'):
        g = clear_group('Map: Clear observations'); ov = overlays(g, '#000000')
        L = paletted(R('n_clear_int.tif', 'Clear observations'), {1: ('1 scene', '#fee08b'), 2: ('2 scenes', '#abdda4'), 3: ('3 scenes', '#66c2a5'), 4: ('4 scenes', '#3288bd')}); g.addLayer(L)
        layout('MapS1_ClearObservations', 'Clear Landsat observations per pixel', ov + [L], [L] + ov, STUDY, note='Path 191, Dec 2024 \u2013 Feb 2025, after cloud, shadow, saturation and ST-uncertainty masking.')
    P.write(os.path.join(BASE, 'qgis', 'Ibadan_StudyArea.qgz'))
    print('ALL MAPS DONE')
except Exception:
    traceback.print_exc()
