import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { Component, onWillStart, proxy, useProps } from "@odoo/owl";

export class MwControlRoom extends Component {
    static template = "ochre_menatwork.ControlRoom";

    props = useProps(standardActionServiceProps);

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = proxy({ data: null, loading: true });
        onWillStart(async () => {
            await this.load();
        });
    }

    async load() {
        this.state.loading = true;
        this.state.data = await this.orm.call("mw.dashboard", "get_data", []);
        this.state.loading = false;
    }

    openTile(tile) {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: tile.label,
            res_model: tile.model,
            domain: tile.domain,
            views: [[false, "list"], [false, "form"]],
            target: "current",
        });
    }

    openStage(step) {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: step.label,
            res_model: "mw.project",
            domain: step.domain,
            views: [[false, "list"], [false, "form"]],
            target: "current",
        });
    }

    openProject(id) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "mw.project",
            res_id: id,
            views: [[false, "form"]],
            target: "current",
        });
    }
}

registry.category("actions").add("ochre_menatwork.control_room", MwControlRoom);
