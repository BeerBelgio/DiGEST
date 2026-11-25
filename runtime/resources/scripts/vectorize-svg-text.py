#!/usr/bin/env python3
"""Convert SVG <text> into real M PLUS Rounded 1c outlines.
Requires: pip install fonttools brotli
Fonts: local checksum-verified M PLUS Rounded 1c, OFL-1.1; no downloads.
Usage: python3 vectorize-svg-text.py profile-garden-preview.svg
"""
import io
import sys
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen

NS="http://www.w3.org/2000/svg"
TAG=lambda name:f"{{{NS}}}{name}"
ET.register_namespace("",NS)
FONT_DIR=Path(__file__).resolve().parents[1] / "assets/fonts/m-plus-rounded-1c"
INSTALLED_WEIGHTS=(100,300,400,500,700,800,900)
# Preserve existing nearest-weight mapping. Additional weights are resources,
# not an implicit typography change for Studio37 or the legacy renderer.
WEIGHTS=(400,500,700,800,900)

def checked_inventory():
    manifest=json.loads((FONT_DIR/"manifest.json").read_text(encoding="utf-8"))
    names={f"m-plus-rounded-1c-latin-{w}-normal.woff2" for w in INSTALLED_WEIGHTS}|{"OFL.txt"}
    if (manifest.get("schema_version")!="1" or manifest.get("family")!="M PLUS Rounded 1c"
        or manifest.get("license")!="OFL-1.1" or manifest.get("subset")!="latin"
        or manifest.get("format")!="woff2"
        or manifest.get("source_repository")!="BeerBelgio/beerbelgio.github.io"
        or manifest.get("source_path")!="assets/fonts/m-plus-rounded-1c"
        or not re.fullmatch(r"[0-9a-f]{40}",manifest.get("source_commit",""))
        or manifest.get("installed_weights")!=list(INSTALLED_WEIGHTS)
        or manifest.get("active_weights")!=list(WEIGHTS)
        or not isinstance(manifest.get("files"),dict)
        or set(manifest["files"])!=names):
        raise ValueError("Invalid local font inventory")
    payloads={}
    for name,expected in manifest["files"].items():
        data=(FONT_DIR/name).read_bytes()
        if (type(expected.get("bytes")) is not int or expected["bytes"]!=len(data)
            or not re.fullmatch(r"[0-9a-f]{64}",expected.get("sha256",""))
            or hashlib.sha256(data).hexdigest()!=expected["sha256"]
            or hashlib.sha1(b"blob "+str(len(data)).encode()+b"\x00"+data).hexdigest()!=expected.get("git_blob")):
            raise ValueError("Local font checksum mismatch: "+name)
        payloads[name]=data
    return manifest,payloads

def load_fonts():
    _,payloads=checked_inventory()
    return {w:TTFont(io.BytesIO(payloads[f"m-plus-rounded-1c-latin-{w}-normal.woff2"]))
            for w in WEIGHTS}

def outlines(font, content, node):
    size=float(node.get("font-size","16"))
    x=float(node.get("x","0"))
    y=float(node.get("y","0"))
    tracking=float(node.get("letter-spacing","0"))
    scale=size/font["head"].unitsPerEm
    cmap=font.getBestCmap()
    glyphset=font.getGlyphSet()
    metrics=font["hmtx"].metrics
    group=ET.Element(TAG("g"),{"fill":node.get("fill","#1C1713"),"aria-label":content,"data-font":"M PLUS Rounded 1c"})
    for letter in content:
        glyph=cmap.get(ord(letter))
        if glyph is None:
            raise ValueError(f"Font subset missing character {letter!r}")
        pen=SVGPathPen(glyphset)
        glyphset[glyph].draw(pen)
        if d:=pen.getCommands():
            ET.SubElement(group,TAG("path"),{"d":d,"transform":f"translate({x:.3f} {y:.3f}) scale({scale:.7f} {-scale:.7f})"})
        x+=metrics[glyph][0]*scale+tracking
    return group

def main():
    if len(sys.argv)!=2:
        raise SystemExit("Usage: python3 vectorize-svg-text.py profile-garden-preview.svg")
    filename=Path(sys.argv[1])
    tree=ET.parse(filename)
    root=tree.getroot()
    fonts=load_fonts()
    converted=0
    for parent in root.iter():
        for index,element in enumerate(list(parent)):
            if element.tag!=TAG("text"):continue
            content="".join(element.itertext())
            fontweight=float(element.get("font-weight","400"))
            nearest=min(WEIGHTS,key=lambda w:abs(w-fontweight))
            group=outlines(fonts[nearest],content,element)
            parent.remove(element)
            parent.insert(index,group)
            converted+=1
    if converted==0:
        raise RuntimeError("No text elements to convert")
    if any(n.tag==TAG("text") for n in root.iter()):
        raise RuntimeError("Remaining SVG text elements")
    tree.write(filename,encoding="utf-8",xml_declaration=True)
    print(f"Converted {converted} text elements to SVG outlines: {filename}")

if __name__=="__main__":main()
