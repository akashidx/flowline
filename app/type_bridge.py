"""Generate a local, optional Photoshop script. No Autoexec, writes, network or open-document edits."""
from sheet import W,H
import json
SCRIPT=r'''#target photoshop
// FLOWLINE • Open the matching unmodified PSD, then File > Scripts > Browse.
// This script creates an unsaved copy. No file is opened, saved or closed by it.
(function() {
    var data=__DATA__;
    function fail(s) {throw new Error(s);}
    try {
        if (app.documents.length === 0) fail("请先打开 / First open " + data.name);
        var src=app.activeDocument;
        if (src.name.toLowerCase()!==data.name.toLowerCase() ||
            Math.abs(src.width.as("px")-data.w)>1 || Math.abs(src.height.as("px")-data.h)>1 ||
            Math.abs(src.resolution-data.dpi)>0.05)
            fail("请打开本次导出的同名原始 PSD / Use the matching original " + data.name);
        var original=src.artLayers.getByName("07 Type");
        if (!original || !original.visible || original.kind !== LayerKind.NORMAL)
            fail("找不到可见文字底层 / Missing original raster type layer");
        var normal="",bold="", i;
        for(i=0; i<app.fonts.length; ++i){
            var name=app.fonts[i].postScriptName;
            if(name==="MicrosoftYaHei" || name==="MicrosoftYaHei-Regular")normal=name;
            if(name==="MicrosoftYaHei-Bold")bold=name;
        }
        if(!normal)fail("需要微软雅黑字体 / Install Microsoft YaHei to use this bridge");
        var copy=src.duplicate(data.name.substring(0,data.name.length-4)+" • Type",false);
        var old=copy.artLayers.getByName("07 Type");
        var group=copy.layerSets.add();
        group.name="08 Editable type";
        group.visible=false;
        for(i=0;i<data.rows.length;++i){
            var r=data.rows[i], l=group.artLayers.add();
            l.kind=LayerKind.TEXT;
            var it=l.textItem;
            it.kind=TextType.POINTTEXT;
            it.contents=r[2];
            it.font=r[4] && bold?bold:normal;
            it.size=new UnitValue(r[3]*72*data.scale/data.dpi,"pt");
            it.justification=(r[5]==="middle"?Justification.CENTER:r[5]==="end"?Justification.RIGHT:Justification.LEFT);
            it.position=[new UnitValue(r[0]*data.scale,"px"),new UnitValue(r[1]*data.scale,"px")];
            var c=new SolidColor();c.rgb.hexValue=r[6];it.color=c;
            l.name=(i+1)+"  "+r[2].substring(0,48);
        }
        group.visible=true;
        old.visible=false;
        alert("已在副本建立 "+data.rows.length+" 个文字层。检查字体和对齐后另存，地图内部标注仍是栅格。"+
            "\nCreated "+data.rows.length+" type layers on a copy. Check fonts and alignment before saving. Map labels remain raster.");
    } catch(e){alert("Flowline • "+e.message);}
})();'''
def build(page,psd_name,dpi):
    rows=[]
    for typ,args,color,_,_ in page.groups['07 Type']:
        if typ!='text':raise ValueError('Non-type mark on type layer')
        x,y,text,size,bold,align=args
        if not text.strip():continue
        rows.append([x,y,text.replace('\x00',''),size,bold,align,color.lstrip('#')])
    w=round(420*dpi/25.4);h=round(w*H/W)
    data=dict(name=psd_name,w=w,h=h,dpi=dpi,scale=w/W,rows=rows)
    return SCRIPT.replace('__DATA__',json.dumps(data,ensure_ascii=True,allow_nan=False))

