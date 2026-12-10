/**
 * fire-years.js — The Fire years control on the map, as well as in the report.
 *
 * glen's param_filters keep features whose property is one of the chosen
 * values, which cannot express a range of years. This plugin applies the
 * range control's [low, high] to:
 *   - the CAL FIRE perimeter layer, so the map shows the fires the report counts;
 *   - the clickable fill of the One fire subject's outlines, so a click on the
 *     map opens a fire the slider shows, not an older one hidden under it.
 * The chosen fire's own outline is left alone: a fire found by name stays
 * outlined whatever its year.
 *
 * Options: param (the control's id), layer (the perimeter layer's id, as
 * collection/asset), field (the year property in the tiles), subject_layers
 * (the subject boundary's MapLibre layers to filter).
 */
export default {
    name: 'fire-years',
    async setup(ctx, options = {}) {
        const param = options.param || 'years';
        const layer = options.layer || 'calfire-2025-firep/firep-pmtiles';
        const field = options.field || 'YEAR_';
        const subjectLayers = options.subject_layers || ['report-subjects-fill'];
        const bus = ctx.params;
        if (!bus || !ctx.map) {
            console.warn('[fire-years] no controls or map; list this plugin after controls.js');
            return;
        }
        await ctx.map.ready;
        const map = ctx.map.map;

        const range = () => {
            const v = bus.values?.[param];
            return Array.isArray(v) && v.length === 2 ? v.map(Number) : null;
        };
        const expr = (r) => (r ? ['all', ['>=', ['get', field], r[0]], ['<=', ['get', field], r[1]]] : null);

        let pendingSubject = true;
        const apply = () => {
            const e = expr(range());
            ctx.map.applyParamFilter(layer, e);
            let missing = false;
            for (const id of subjectLayers) {
                if (!map.getLayer(id)) { missing = true; continue; }
                map.setFilter(id, e);
            }
            pendingSubject = missing;
        };
        apply();
        bus.subscribe(apply);
        // The report adds its subject outlines after the plugins are set up.
        const onStyle = () => { if (pendingSubject) apply(); else map.off('styledata', onStyle); };
        map.on('styledata', onStyle);
    },
};
