# Fig. 1  Ibadan study area map (PyQGIS 4.x), same layout style as the Upper Benue map.
# Run from the QGIS Python console:  exec(open(r'<this file>', encoding='utf-8').read())
import os, traceback
from qgis.core import *
from qgis.PyQt.QtGui import QColor, QFont

BASE = os.path.dirname(os.path.dirname(os.path.abspath(FIG1_SCRIPT))) if 'FIG1_SCRIPT' in globals() else r'.'
GP = os.path.join(BASE, 'data', 'vector', 'ibadan.gpkg')
NG = os.path.join(BASE, 'qgis', 'nigeria.gpkg')
HS = os.path.join(BASE, 'data', 'maps', 'hillshade.tif')
OUT = os.path.join(BASE, 'figures')
FONT = 'Arial'

def en(p):
    import qgis.core as qc
    o = qc
    for part in p.split('.'): o = getattr(o, part)
    return o

P = QgsProject.instance(); P.clear()
UTM = QgsCoordinateReferenceSystem('EPSG:32631'); WGS = QgsCoordinateReferenceSystem('EPSG:4326'); P.setCrs(UTM)

def tfmt(size, color='#222222', bold=False, italic=False, buf=0.0, spacing=0.0):
    f = QgsTextFormat(); q = QFont(FONT); q.setBold(bold); q.setItalic(italic)
    if spacing: q.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    f.setFont(q); f.setSize(size); f.setColor(QColor(color))
    if buf:
        b = QgsTextBufferSettings(); b.setEnabled(True); b.setSize(buf); b.setColor(QColor(255, 255, 255, 235)); f.setBuffer(b)
    return f

def V(gpkg, name, title, subset=None):
    L = QgsVectorLayer(f'{gpkg}|layername={name}', title, 'ogr')
    if not L.isValid(): raise RuntimeError('invalid layer ' + name)
    if subset: L.setSubsetString(subset)
    P.addMapLayer(L, False); return L

def fill(L, color='0,0,0,0', outline='#000000', width=0.3, ostyle='solid'):
    L.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({'color': color, 'outline_color': outline, 'outline_width': str(width), 'outline_style': ostyle})))
    return L

def label(L, expr, fmt, placement='OverPoint', dist=0.8, priority=5, display_all=False):
    s = QgsPalLayerSettings(); s.fieldName = expr; s.isExpression = True; s.setFormat(fmt)
    s.placement = en(f'Qgis.LabelPlacement.{placement}'); s.dist = dist; s.priority = priority; s.displayAll = display_all
    L.setLabeling(QgsVectorLayerSimpleLabeling(s)); L.setLabelsEnabled(True)

try:
    # ---------------- layers (unfiltered GeoPackage layers first, then filtered ones)
    hs = QgsRasterLayer(HS, 'Hillshade')
    r = QgsSingleBandGrayRenderer(hs.dataProvider(), 1)
    ce = QgsContrastEnhancement(hs.dataProvider().dataType(1))
    ce.setContrastEnhancementAlgorithm(QgsContrastEnhancement.ContrastEnhancementAlgorithm.StretchToMinimumMaximum)
    ce.setMinimumValue(70); ce.setMaximumValue(230); r.setContrastEnhancement(ce); r.setOpacity(0.30); hs.setRenderer(r)
    P.addMapLayer(hs, False)

    lga = fill(V(GP, 'lga', 'LGA boundary'), outline='#8c8c8c', width=0.25, ostyle='dash')
    label(lga, "upper(regexp_replace(\"lga\", 'Ibadan(?=[A-Z])', 'Ibadan '))", tfmt(6.5, '#8a8a8a', italic=True, spacing=0.8), 'Horizontal', 0, 2)
    ring = fill(V(GP, 'rural_ring', 'Rural reference ring'), '#dcefd6', '#3d9140', 0.45)
    urban = fill(V(GP, 'urban_extent', 'Urban extent (IO 2023 built-up \u2265 50 %)'), '#f6d5cf', '#c62828', 0.7)
    core = fill(V(GP, 'core_5lga_old', 'Five inner-city LGAs'), outline='#333333', width=0.45, ostyle='dot')
    study = fill(V(GP, 'study_area', 'Study area boundary (urban extent + 10 km)'), outline='#111111', width=0.7, ostyle='dash')
    water = fill(V(GP, 'water', 'Water body'), '#a9cbe8', '#1f5fa8', 0.25)
    roads = V(GP, 'roads_osm', 'Roads')
    cats = [QgsRendererCategory(v, QgsLineSymbol.createSimple({'color': c, 'width': str(w), 'capstyle': 'round', 'joinstyle': 'round'}), lab)
            for v, lab, c, w in [('motorway', 'Expressway', '#5a5a5a', 0.85), ('trunk', 'Trunk road', '#6e6e6e', 0.55), ('primary', 'Primary road', '#a5a5a5', 0.35)]]
    roads.setRenderer(QgsCategorizedSymbolRenderer('highway', cats))
    trans = V(GP, 'transects', 'W\u2013E and N\u2013S transects')
    trans.setRenderer(QgsSingleSymbolRenderer(QgsLineSymbol.createSimple({'color': '#1f5fa8', 'width': '0.45', 'line_style': 'dash'})))
    ctry = V(NG, 'africa_countries', 'Countries')
    states = V(NG, 'nigeria_states', 'States')
    # filtered layers
    towns = V(GP, 'labels', 'Town', "tier IN ('town','both')")
    towns.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({'name': 'circle', 'color': '#d7301f', 'outline_color': '#ffffff', 'outline_width': '0.35', 'size': '2.3'})))
    label(towns, '"FULL_NAME"', tfmt(7.5, '#1a1a1a', buf=0.7), 'OrderedPositionsAroundPoint', 0.8, 9)
    KEY = ['Eleyele', 'Mokola', 'Dugbe', 'Mapo', 'Bere', 'Yemetu', 'University of Ibadan', 'Old Bodija', 'Agodi GRA', 'Oke-Ado',
           'Molete', 'Challenge', 'Agugu', 'Oluyole', 'Monatan', 'Sango']
    dists = V(GP, 'labels', 'Inner-city district', "tier = 'district' AND FULL_NAME IN (" + ",".join("'" + k + "'" for k in KEY) + ")")
    dists.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({'name': 'circle', 'color': '#111111', 'outline_color': '#ffffff', 'outline_width': '0.25', 'size': '1.5'})))
    label(dists, '"FULL_NAME"', tfmt(6, '#333333', buf=0.6), 'OrderedPositionsAroundPoint', 0.4, 8, display_all=True)
    wlab = V(GP, 'water', 'Water labels', "name <> ''")
    wlab.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({'color': '0,0,0,0', 'outline_style': 'no'})))
    label(wlab, '"name"', tfmt(6.8, '#1f5fa8', italic=True, buf=0.7), 'Horizontal', 0, 7)
    ctry.setRenderer(QgsCategorizedSymbolRenderer('iso3', [
        QgsRendererCategory('NGA', QgsFillSymbol.createSimple({'color': '#fbfaf6', 'outline_color': '#5a5a5a', 'outline_width': '0.35'}), 'Nigeria'),
        QgsRendererCategory('', QgsFillSymbol.createSimple({'color': '#e4e4e1', 'outline_color': '#5a5a5a', 'outline_width': '0.35'}), 'Neighbouring countries')]))
    states.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({'color': '0,0,0,0', 'outline_color': '#b5b5b5', 'outline_width': '0.15'})))
    oyo = V(NG, 'nigeria_states', 'Oyo State', "name = 'Oyo'")
    oyo.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({'color': '#f3e3bf', 'outline_color': '#7a5a2a', 'outline_width': '0.3'})))
    label(oyo, "'Oyo'", tfmt(6.5, '#7a5a2a', bold=True), 'OverPoint', 0, 5)
    ins_study = V(GP, 'study_area', 'Study area (inset)')
    ins_study.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({'color': '#d7301f', 'outline_color': '#8b1a10', 'outline_width': '0.3'})))

    root = P.layerTreeRoot()
    g1 = root.addGroup('Fig 1 main map')
    for L in [towns, dists, wlab, trans, roads, water, study, core, urban, ring, lga, hs]: g1.addLayer(L)
    g2 = root.addGroup('Fig 1 inset (Nigeria)')
    for L in [ins_study, oyo, states, ctry]: g2.addLayer(L)

    # ---------------- layout 260 x 200 mm
    lm = P.layoutManager()
    lay = QgsPrintLayout(P); lay.initializeDefaults(); lay.setName('Fig1_Ibadan'); lm.addLayout(lay)
    lay.pageCollection().page(0).setPageSize(QgsLayoutSize(260, 200))

    main = QgsLayoutItemMap(lay); main.attemptMove(QgsLayoutPoint(12, 8)); main.attemptResize(QgsLayoutSize(174, 182))
    main.setCrs(UTM); main.setLayers([towns, dists, wlab, trans, roads, water, study, core, urban, ring, lga, hs]); main.setKeepLayerSet(True)
    e = study.extent(); c = e.center(); h = e.height() * 1.04; w = h * 174 / 182
    if w < e.width() * 1.04: w = e.width() * 1.04; h = w * 182 / 174
    main.zoomToExtent(QgsRectangle(c.x() - w/2, c.y() - h/2, c.x() + w/2, c.y() + h/2))
    main.setFrameEnabled(True); main.setFrameStrokeWidth(QgsLayoutMeasurement(0.4)); main.setBackgroundColor(QColor('#ffffff'))
    grid = QgsLayoutItemMapGrid('Graticule', main); main.grids().addGrid(grid)
    grid.setCrs(WGS); grid.setIntervalX(0.1); grid.setIntervalY(0.1)
    grid.setStyle(en('Qgis.MapGridStyle.Lines')); grid.setGridLineColor(QColor(120, 120, 120, 70)); grid.setGridLineWidth(0.12)
    grid.setFrameStyle(en('Qgis.MapGridFrameStyle.ExteriorTicks')); grid.setFrameWidth(1.5); grid.setFramePenSize(0.25)
    grid.setAnnotationEnabled(True); grid.setAnnotationFormat(en('Qgis.MapGridAnnotationFormat.DegreeMinute')); grid.setAnnotationPrecision(0)
    grid.setAnnotationTextFormat(tfmt(7, '#333333')); grid.setAnnotationFrameDistance(0.8)
    for side in ['Left', 'Right', 'Top', 'Bottom']:
        bs = en(f'Qgis.MapGridBorderSide.{side}')
        grid.setAnnotationPosition(en('Qgis.MapGridAnnotationPosition.OutsideMapFrame'), bs)
        grid.setAnnotationDirection(en('Qgis.MapGridAnnotationDirection.Vertical' if side in ('Left', 'Right') else 'Qgis.MapGridAnnotationDirection.Horizontal'), bs)
        grid.setAnnotationDisplay(en('Qgis.MapGridComponentVisibility.ShowAll'), bs)
    lay.addLayoutItem(main)

    inset = QgsLayoutItemMap(lay); inset.attemptMove(QgsLayoutPoint(196, 8)); inset.attemptResize(QgsLayoutSize(58, 54))
    inset.setCrs(UTM); inset.setLayers([ins_study, oyo, states, ctry]); inset.setKeepLayerSet(True)
    xf = QgsCoordinateTransform(WGS, UTM, P)
    inset.zoomToExtent(xf.transformBoundingBox(QgsRectangle(2.4, 3.9, 15.0, 14.2)))
    inset.setFrameEnabled(True); inset.setFrameStrokeWidth(QgsLayoutMeasurement(0.35)); inset.setBackgroundColor(QColor('#ffffff'))
    lay.addLayoutItem(inset)
    t = QgsLayoutItemLabel(lay); t.setText('Nigeria'); t.setTextFormat(tfmt(8, '#333333', bold=True))
    t.setBackgroundEnabled(True); t.setBackgroundColor(QColor(255, 255, 255, 220))
    t.attemptMove(QgsLayoutPoint(197.2, 9.2)); t.attemptResize(QgsLayoutSize(13, 4.5)); lay.addLayoutItem(t)

    na = QgsLayoutItemPicture(lay); na.setPicturePath(':/images/north_arrows/layout_default_north_arrow.svg')
    na.attemptMove(QgsLayoutPoint(172, 11)); na.attemptResize(QgsLayoutSize(9, 13)); na.setBackgroundEnabled(False); lay.addLayoutItem(na)

    sb = QgsLayoutItemScaleBar(lay); sb.setStyle('Single Box'); sb.setLinkedMap(main)
    sb.setUnits(en('Qgis.DistanceUnit.Kilometers')); sb.setUnitLabel('km'); sb.setUnitsPerSegment(5)
    sb.setNumberOfSegments(4); sb.setNumberOfSegmentsLeft(0); sb.setHeight(1.8); sb.setTextFormat(tfmt(7, '#222222'))
    sb.setBackgroundEnabled(False); sb.setTextFormat(tfmt(7, '#222222', buf=0.8))
    sb.attemptMove(QgsLayoutPoint(16, 180)); lay.addLayoutItem(sb); sb.refresh()

    lg = QgsLayoutItemLegend(lay); lg.setLinkedMap(main)
    lg.setSyncMode(Qgis.LegendSyncMode.Manual) if hasattr(lg, 'setSyncMode') else lg.setAutoUpdateModel(False)
    rg = lg.model().rootGroup(); rg.removeAllChildren()
    entries = [(towns, 'Town'), (dists, 'Inner-city district'), (roads, None), (trans, 'W\u2013E and N\u2013S transects'), (water, 'Water body'),
               (urban, 'Urban extent (IO 2023 built-up \u2265 50 %)'), (ring, 'Rural reference ring'), (study, 'Study area (urban extent + 10 km)'),
               (core, 'Five inner-city LGAs'), (lga, 'LGA boundary'), (oyo, 'Oyo State (inset)'), (ins_study, 'Study area (inset)')]
    for L, nm in entries:
        n = rg.addLayer(L)
        if nm:
            QgsLegendRenderer.setNodeLegendStyle(n, en('Qgis.LegendComponent.Hidden'))
            QgsMapLayerLegendUtils.setLegendNodeUserLabel(n, 0, nm)
        else:
            QgsLegendRenderer.setNodeLegendStyle(n, en('Qgis.LegendComponent.Hidden'))
        lg.model().refreshLayerLegend(n)
    lg.setTitle('Legend')
    for comp, sz, b in [('Title', 9, True), ('Subgroup', 7.5, True), ('SymbolLabel', 7.5, False)]:
        st = lg.style(en(f'Qgis.LegendComponent.{comp}')); st.setTextFormat(tfmt(sz, '#222222', bold=b)); lg.setStyle(en(f'Qgis.LegendComponent.{comp}'), st)
    for comp, top in [('Symbol', 2.0), ('SymbolLabel', 2.0)]:
        st = lg.style(en(f'Qgis.LegendComponent.{comp}')); st.setMargin(QgsLegendStyle.Side.Top, top); lg.setStyle(en(f'Qgis.LegendComponent.{comp}'), st)
    lg.setSymbolWidth(7); lg.setSymbolHeight(3.6)
    lg.attemptMove(QgsLayoutPoint(196, 68)); lg.setFrameEnabled(False); lay.addLayoutItem(lg)
    lg.updateLegend(); lg.adjustBoxSize(); lg.refresh()

    src = QgsLayoutItemLabel(lay)
    src.setText('Data: Impact Observatory LULC 2023 (built-up); OpenStreetMap contributors (roads); GRID3 Nigeria (settlements, LGAs); '
                'Copernicus DEM GLO-30 (hillshade); Natural Earth / OCHA (boundaries). CRS: WGS 84 / UTM zone 31N.')
    src.setTextFormat(tfmt(5.5, '#555555')); src.attemptMove(QgsLayoutPoint(196, 178)); src.attemptResize(QgsLayoutSize(58, 16)); lay.addLayoutItem(src)

    P.write(os.path.join(BASE, 'qgis', 'Ibadan_StudyArea.qgz'))
    ex = QgsLayoutExporter(lay)
    ims = QgsLayoutExporter.ImageExportSettings(); ims.dpi = 300
    for f in ('Fig1_StudyArea.png', 'Fig1_StudyArea.pdf'):
        if os.path.exists(os.path.join(OUT, f)): os.remove(os.path.join(OUT, f))
    r1 = ex.exportToImage(os.path.join(OUT, 'Fig1_StudyArea.png'), ims)
    pds = QgsLayoutExporter.PdfExportSettings(); pds.rasterizeWholeImage = False
    r2 = ex.exportToPdf(os.path.join(OUT, 'Fig1_StudyArea.pdf'), pds)
    print('Fig 1 exported', r1, r2)
    if 'iface' in globals(): iface.openLayoutDesigner(lay)
except Exception:
    traceback.print_exc()
