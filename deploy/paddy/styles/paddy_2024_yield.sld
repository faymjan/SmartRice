<?xml version="1.0" encoding="UTF-8"?>
<StyledLayerDescriptor xmlns="http://www.opengis.net/sld" version="1.0.0">
  <NamedLayer><Name>paddy_2024_yield</Name><UserStyle><Name>paddy_2024_yield</Name>
    <Title>籽粒产量</Title>
    <FeatureTypeStyle><Rule><RasterSymbolizer><Opacity>1</Opacity>
        <ColorMap type="intervals" extended="true">
          <ColorMapEntry color="#AAFF01" quantity="525" opacity="1" label="&lt;525"/>
          <ColorMapEntry color="#FFFF01" quantity="600" opacity="1" label="525 - 600"/>
          <ColorMapEntry color="#E54B01" quantity="650.00000000000011" opacity="1" label="600 - 650"/>
          <ColorMapEntry color="#A80000" quantity="1.7976931348623157e+308" opacity="1" label="&gt;650"/>
        </ColorMap>
    </RasterSymbolizer></Rule></FeatureTypeStyle>
  </UserStyle></NamedLayer>
</StyledLayerDescriptor>
