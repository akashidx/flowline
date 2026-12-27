"""Run real export-map UI with the isolated picker and local 5.1 layout."""
import exportmap7_view as original
import map7_view as host

def page():
    check=original.CHECK.replace("lang=language;", "lang=language;")
    check=check.replace("if(kind!=='map'){g('ids').click();await ready()}",
     """g('classic').click();await ready();layout();
        assert(g('layerSet').disabled&&g('ids').parentElement.hidden&&g('classic').checked,'5.1 controls');
        assert(g('nareas').textContent===(kind==='dxf'?'–':'12 / 12'),'network only for classic DXF');
        assert(g('symrow').hidden===(kind!=='dxf'));
        button('svg').click();await ready();assert(!g('layerSet').disabled&&g('nareas').textContent==='12 / 12','restore layers');
        button(kind).click();await ready();assert(g('classic').checked&&g('layerSet').disabled);""")
    check=check.replace("if(kind!=='map'&&kind!=='missing')g('ids').click();",
     """g('classic').click();""")
    return original.make().replace(original.CHECK,check)

if __name__=='__main__':
    cases=[('zh',1360,820,'dxf'),('en',980,660,'map'),('zh',1120,730,'emf'),
           ('en',1120,730,'dxf'),('zh',1000,710,'map'),('en',1024,690,'emf')]
    host.test(len(cases),prefix='map-export-',cases=cases,source_factory=page,bind=original.bind)
