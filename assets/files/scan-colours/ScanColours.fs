FeatureScript 2399;
import(path : "onshape/std/common.fs", version : "2399.0");

// Colour table baked from Ps4_Slim's photo texture by bake_scan_colours.py.
// Each row: [part name, red, green, blue] with 0-255 values. Row N is used for any
// part whose name ends in "colNN" (for example "Ps4_Slim_col03" takes row 3).
const SCAN_COLOURS = [
    ["Ps4_Slim_col01", 19, 19, 15],
    ["Ps4_Slim_col02", 42, 41, 36],
    ["Ps4_Slim_col03", 59, 59, 55],
    ["Ps4_Slim_col04", 73, 83, 64],
    ["Ps4_Slim_col05", 91, 100, 79],
    ["Ps4_Slim_col06", 82, 121, 90],
    ["Ps4_Slim_col07", 109, 120, 102],
    ["Ps4_Slim_col08", 160, 121, 77],
    ["Ps4_Slim_col09", 91, 154, 113],
    ["Ps4_Slim_col10", 112, 160, 115],
    ["Ps4_Slim_col11", 137, 150, 116],
    ["Ps4_Slim_col12", 183, 157, 103],
    ["Ps4_Slim_col13", 218, 151, 89],
    ["Ps4_Slim_col14", 155, 169, 142],
    ["Ps4_Slim_col15", 190, 186, 162],
    ["Ps4_Slim_col16", 213, 215, 205]
];

const DIGITS = { "0" : 0, "1" : 1, "2" : 2, "3" : 3, "4" : 4, "5" : 5, "6" : 6, "7" : 7, "8" : 8, "9" : 9 };

function digitsToNumber(s is string) returns number
{
    var n = 0;
    for (var ch in splitIntoCharacters(s))
    {
        n = n * 10 + DIGITS[ch];
    }
    return n;
}

annotation { "Feature Type Name" : "Scan colours",
             "Feature Type Description" : "Paints the colour-group parts of an imported scan with the colours baked from its photo texture." }
export const scanColours = defineFeature(function(context is Context, id is Id, definition is map)
    precondition
    {
        annotation { "Name" : "Scan parts (leave empty for all parts)",
                     "Filter" : EntityType.BODY && AllowMeshGeometry.YES }
        definition.parts is Query;

        annotation { "Name" : "Brighten", "Default" : false,
                     "Description" : "Lifts the colours a little, since photo textures often look dark under CAD lighting." }
        definition.brighten is boolean;
    }
    {
        var parts = definition.parts;
        if (isQueryEmpty(context, parts))
        {
            parts = qSketchFilter(qConstructionFilter(qEverything(EntityType.BODY), ConstructionObject.NO), SketchObject.NO);
        }

        var painted = 0;
        var skipped = 0;
        for (var part in evaluateQuery(context, parts))
        {
            const name = getProperty(context, { "entity" : part, "propertyType" : PropertyType.NAME });
            const found = match(name, ".*col(\\d+).*");
            if (!found.hasMatch)
            {
                skipped += 1;
                continue;
            }
            const row = digitsToNumber(found.captures[1]) - 1;
            if (row < 0 || row >= size(SCAN_COLOURS))
            {
                skipped += 1;
                continue;
            }

            var rgb = [SCAN_COLOURS[row][1], SCAN_COLOURS[row][2], SCAN_COLOURS[row][3]];
            for (var k = 0; k < 3; k += 1)
            {
                rgb[k] = rgb[k] / 255;
                if (definition.brighten)
                {
                    rgb[k] = min(1, 0.15 + rgb[k] * 1.1);
                }
            }

            setProperty(context, {
                    "entities" : part,
                    "propertyType" : PropertyType.APPEARANCE,
                    "value" : color(rgb[0], rgb[1], rgb[2])
            });
            painted += 1;
        }

        if (painted == 0)
        {
            throw regenError("No parts named like \"..._col01\" were found. Rename the colour-group parts or select them.", ["parts"]);
        }
        if (skipped > 0)
        {
            reportFeatureInfo(context, id, "Painted " ~ painted ~ " parts; skipped " ~ skipped ~ " without a colNN name.");
        }
    });
