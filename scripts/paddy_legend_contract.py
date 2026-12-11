"""Generate paddy legends and SLDs from the authoritative JPG legend contract."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = ROOT / 'deploy/paddy/legend-contract-v1.json'
MANIFEST_PATH = ROOT / 'deploy/paddy/manifest.json'
PREVIEW_MANIFEST_PATH = ROOT / 'deploy/paddy/preview-manifest.json'
OPERATORS = [
    'MIN_INCLUSIVE_MAX_EXCLUSIVE',
    'MIN_INCLUSIVE_MAX_EXCLUSIVE',
    'MIN_INCLUSIVE_MAX_INCLUSIVE',
    'MIN_EXCLUSIVE_MAX_EXCLUSIVE',
]


def _load_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def load_legend_contract(path=CONTRACT_PATH):
    contract = _load_json(path)
    if contract.get('contract') != 'LEGEND_CONTRACT_V1':
        raise ValueError('Invalid legend contract version')
    if contract.get('classificationType') != 'DISCRETE_INTERVALS':
        raise ValueError('Unsupported legend classification type')
    if contract.get('legendOrder') != 'LOW_TO_HIGH':
        raise ValueError('Unsupported legend order')
    nodata = contract.get('nodata') or {}
    if nodata != {
        'color': '#FFFFFF',
        'label': 'NoData',
        'rendering': 'TRANSPARENT_WMS_WHITE_JPG',
    }:
        raise ValueError('Invalid NoData legend contract')

    entries = {}
    for entry in contract.get('entries') or []:
        year = entry.get('year')
        semantic_key = entry.get('semanticKey')
        key = (year, semantic_key)
        breaks = entry.get('breaks') or []
        labels = entry.get('labels') or []
        colors = entry.get('colors') or []
        if (not isinstance(year, int) or year <= 0 or not semantic_key
                or entry.get('applicableYears') != [year]
                or len(breaks) != 3 or not all(isinstance(value, (int, float)) and math.isfinite(value) for value in breaks)
                or not all(left < right for left, right in zip(breaks, breaks[1:]))
                or len(labels) != 4 or not all(isinstance(label, str) and label for label in labels)
                or len(colors) != 4 or not all(isinstance(color, str) and len(color) == 7 and color.startswith('#') for color in colors)
                or entry.get('source') != 'AUTHORITATIVE_JPG'
                or not isinstance(entry.get('sourceVersion'), str) or len(entry['sourceVersion']) != 64
                or key in entries):
            raise ValueError(f'Invalid legend entry: {year}/{semantic_key}')
        entries[key] = entry
    if len(entries) != 16:
        raise ValueError(f'Expected 16 legend entries, found {len(entries)}')
    return contract, entries


def legend_contract(year, key, title=None, thresholds=None, statistics=None):
    contract, entries = load_legend_contract()
    try:
        entry = entries[(year, key)]
    except KeyError as exception:
        raise ValueError(f'Missing authoritative legend: {year}/{key}') from exception
    if title is not None and title != entry['displayName']:
        raise ValueError(f'Legend title mismatch: {year}/{key}')

    breaks = entry['breaks']
    classes = []
    for index, color in enumerate(entry['colors']):
        classes.append({
            'order': index + 1,
            'label': entry['labels'][index],
            'color': color.upper(),
            'min': None if index == 0 else breaks[index - 1],
            'max': None if index == 3 else breaks[index],
            'operator': OPERATORS[index],
        })
    nodata = contract['nodata']
    return {
        'semantic_key': key,
        'year': year,
        'applicable_years': entry['applicableYears'],
        'legend_title': entry['displayName'],
        'legend_unit': entry['unit'],
        'classification_type': contract['classificationType'],
        'breaks': breaks,
        'labels': entry['labels'],
        'colors': [color.upper() for color in entry['colors']],
        'legend_order': contract['legendOrder'],
        'legend_classes': classes,
        'nodata_color': nodata['color'],
        'nodata_label': nodata['label'],
        'nodata_rendering': nodata['rendering'],
        'source': entry['source'],
        'source_version': entry['sourceVersion'].lower(),
    }


def sld_text(name, legend):
    entries = []
    for item in legend['legend_classes']:
        upper = item['max']
        if upper is None:
            upper = 1.7976931348623157e308
        elif item['operator'] == 'MIN_INCLUSIVE_MAX_INCLUSIVE':
            upper = math.nextafter(upper, math.inf)
        entries.append(
            f'          <ColorMapEntry color="{item["color"]}" quantity="{upper:.17g}" '
            f'opacity="1" label="{escape(item["label"])}"/>'
        )
    return '\n'.join([
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<StyledLayerDescriptor xmlns="http://www.opengis.net/sld" version="1.0.0">',
        f'  <NamedLayer><Name>{name}</Name><UserStyle><Name>{name}</Name>',
        f'    <Title>{escape(legend["legend_title"])}</Title>',
        '    <FeatureTypeStyle><Rule><RasterSymbolizer><Opacity>1</Opacity>',
        '        <ColorMap type="intervals" extended="true">',
        *entries,
        '        </ColorMap>',
        '    </RasterSymbolizer></Rule></FeatureTypeStyle>',
        '  </UserStyle></NamedLayer>',
        '</StyledLayerDescriptor>',
        '',
    ])


def preview_asset_index():
    preview_manifest = _load_json(PREVIEW_MANIFEST_PATH)
    if preview_manifest.get('contract') != 'FULL_AREA_PADDY_CONDITION_PREVIEW_V1':
        raise ValueError('Invalid preview manifest contract')
    return {(asset['year'], asset['semanticKey']): asset for asset in preview_manifest.get('assets') or []}


def validate_asset_legend(asset, style_bytes):
    expected = legend_contract(asset['year'], asset['semanticKey'], asset['displayLabel'])
    preview = preview_asset_index().get((asset['year'], asset['semanticKey']))
    valid = (
        asset.get('legend') == expected
        and preview is not None
        and expected['source_version'] == preview['checksumSha256'].lower()
        and style_bytes == sld_text(asset['style'], expected).encode('utf-8')
    )
    if not valid:
        raise ValueError(f'Authoritative JPG legend/SLD contract mismatch: {asset["year"]}/{asset["semanticKey"]}')


def generate_assets(source_root=None):
    manifest = _load_json(MANIFEST_PATH)
    previews = preview_asset_index()
    _, entries = load_legend_contract()
    asset_keys = {(asset['year'], asset['semanticKey']) for asset in manifest['assets']}
    if asset_keys != set(entries) or asset_keys != set(previews):
        raise ValueError('Manifest, preview, and legend contract keys differ')

    for asset in manifest['assets']:
        key = (asset['year'], asset['semanticKey'])
        if source_root is not None:
            source = source_root / asset['sourceRelativePath']
            with source.open('rb') as stream:
                checksum = hashlib.file_digest(stream, 'sha256').hexdigest()
            if checksum != asset['sha256']:
                raise ValueError(f'Source changed: {source.name}')
        legend = legend_contract(*key, title=asset['displayLabel'])
        if legend['source_version'] != previews[key]['checksumSha256'].lower():
            raise ValueError(f'Preview source version mismatch: {key[0]}/{key[1]}')
        sld = sld_text(asset['style'], legend).encode('utf-8')
        (MANIFEST_PATH.parent / asset['styleFile']).write_bytes(sld)
        asset['displayLabel'] = legend['legend_title']
        asset['unit'] = legend['legend_unit']
        asset['legend'] = legend
        asset['styleSha256'] = hashlib.sha256(sld).hexdigest()
        asset['sourceStyleSha256'] = asset['styleSha256']
        print(f'{key[0]}/{key[1]}: AUTHORITATIVE_JPG', flush=True)

    manifest['legendContract'] = 'LEGEND_CONTRACT_V1'
    MANIFEST_PATH.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
        newline='\n',
    )


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path)
    args = parser.parse_args()
    generate_assets(args.source_root)
