# Shared base-instruction renderer; bridges and agent manifests are built below.
{pkgs}: let
  source = ../../chezmoi/dot_config/instructions/agent-defaults.md;
  skillSource = builtins.path {
    name = "agent-skills";
    path = ../../ai-tools/skills;
    filter = file: _: baseNameOf file != "__pycache__" && !(pkgs.lib.hasSuffix ".pyc" file);
  };
  modelTiers = import ./model-tiers.nix;
  manifest = ./agent-instruction-targets.json;
  inherit (builtins.fromJSON (builtins.readFile manifest)) targets;
  render = name:
    pkgs.runCommand targets.${name}.filename {
      nativeBuildInputs = [pkgs.python3];
    } ''
      python3 ${../../scripts/render-agent-instructions.py} \
        --source ${source} --manifest ${manifest} render ${name} > "$out"
    '';
in {
  inherit source render;

  # Claude reads the original plugin. Other clients need portable front matter.
  portableSkills =
    pkgs.runCommand "portable-agent-skills" {
      nativeBuildInputs = [pkgs.yq-go];
    } ''
      mkdir -p "$out"
      cp -R ${skillSource}/. "$out/"
      target="$out/ops-agent/SKILL.md"
      chmod u+w "$target"
      yq --front-matter=process 'del(.argument-hint, .user-invocable)' \
        ${skillSource}/ops-agent/SKILL.md > "$target"
    '';

  # Generate one Copilot prompt file per skill so VS Code prompt discovery can
  # see the same rule content without changing the Claude plugin structure.
  # Prompt files are invoked on demand via `/` in Copilot Chat, so they carry
  # no per-session token cost.
  copilotSkillBridgeDir = pkgs.runCommand "copilot-skill-bridge-prompts" {} ''
    mkdir -p "$out"

    for skill_dir in ${../../ai-tools/skills}/*; do
      [ -d "$skill_dir" ] || continue
      skill_name=$(basename "$skill_dir")
      skill_file="$skill_dir/SKILL.md"
      [ -f "$skill_file" ] || continue

      out_file="$out/$skill_name.prompt.md"
      {
        printf -- '---\n'
        printf 'description: "Copilot bridge for ai-tools/skills/%s/SKILL.md"\n' "$skill_name"
        printf 'name: "Skill Bridge - %s"\n' "$skill_name"
        printf 'mode: ask\n'
        printf -- '---\n\n'
        printf '# Skill Bridge: %s\n\n' "$skill_name"
        printf 'Source: ai-tools/skills/%s/SKILL.md\n\n' "$skill_name"
        cat "$skill_file"
      } > "$out_file"
    done
  '';

  # Generate one Copilot prompt file per agent so VS Code prompt discovery can
  # apply agent guidance even without first-class agent marketplace support.
  copilotAgentBridgeDir = pkgs.runCommand "copilot-agent-bridge-prompts" {} ''
    mkdir -p "$out"
    agents_root='${../../ai-tools/agents}'

    for agent_file in "$agents_root"/*.agent.md; do
      [ -f "$agent_file" ] || continue
      agent_name=$(basename "$agent_file" .agent.md)
      out_file="$out/$agent_name.prompt.md"

      {
        printf -- '---\n'
        printf 'description: "Copilot bridge for ai-tools/agents/%s.agent.md"\n' "$agent_name"
        printf 'name: "Agent Bridge - %s"\n' "$agent_name"
        printf 'mode: agent\n'
        printf -- '---\n\n'
        printf '# Agent Bridge: %s\n\n' "$agent_name"
        printf 'Source: ai-tools/agents/%s.agent.md\n\n' "$agent_name"
        cat "$agent_file"
      } > "$out_file"
    done
  '';

  # Copilot CLI resolves personal agents first by ID and accepts display names
  # on invocation. Qualify both so a repository can use the original role name.
  # Dispatch selects Copilot's catalog model for the tier. A Claude alias here
  # would pin that role independently of the caller's global selection.
  copilotPersonalAgentDir =
    pkgs.runCommand "copilot-personal-agents" {
      nativeBuildInputs = [pkgs.yq-go];
    } ''
      mkdir -p "$out"
      for agent in ${../../ai-tools/agents}/*.agent.md; do
        filename=$(basename "$agent" .agent.md)
        export agent_id="nix-config-$filename"
        yq --front-matter=process '.name = strenv(agent_id) | del(.model)' "$agent" > "$out/$agent_id.agent.md"
      done
    '';

  # Generate a Copilot plugin marketplace manifest and per-plugin metadata
  # from the existing ai-tools/skills and ai-tools/agents source trees.
  # Output layout mirrors the awesome-copilot plugin registry format:
  #   marketplace.json          — root registry consumed by `copilot plugin`
  #   skills/<name>/plugin.json — per-skill metadata
  #   agents/<name>/plugin.json — per-agent metadata
  copilotPluginManifestDir =
    pkgs.runCommand "copilot-plugin-manifest" {
      nativeBuildInputs = [pkgs.jq];
    } ''
      mkdir -p "$out"
      agents_root='${../../ai-tools/agents}'

      # Extract a scalar value from the first YAML frontmatter block.
      # Strips surrounding single or double quotes from the value.
      extract_field() {
        local field="$1" file="$2"
        awk -v f="$field" '
          /^---/ { found++; next }
          found == 1 && $0 ~ "^" f ": " {
            sub("^" f ": *", "")
            gsub(/^'"'"'|'"'"'$|^"|"$/, "")
            print; exit
          }
          found >= 2 { exit }
        ' "$file"
      }

      marketplace_entries='[]'

      for skill_dir in ${../../ai-tools/skills}/*; do
        [ -d "$skill_dir" ] || continue
        skill_name=$(basename "$skill_dir")
        skill_file="$skill_dir/SKILL.md"
        [ -f "$skill_file" ] || continue

        mkdir -p "$out/skills/$skill_name"
        skill_description=$(extract_field description "$skill_file")

        jq -n \
          --arg name "$skill_name" \
          --arg description "$skill_description" \
          '{name: $name, description: $description, version: "1.0.0",
            skills: [("./skills/" + $name)]}' \
          > "$out/skills/$skill_name/plugin.json"

        marketplace_entries=$(jq -n \
          --argjson existing "$marketplace_entries" \
          --arg name "$skill_name" \
          --arg description "$skill_description" \
          '$existing + [{name: $name,
                          source: ("./skills/" + $name),
                          description: $description,
                          version: "1.0.0",
                          type: "skill"}]')
      done

      for agent_file in "$agents_root"/*.agent.md; do
        [ -f "$agent_file" ] || continue
        agent_name=$(basename "$agent_file" .agent.md)

        mkdir -p "$out/agents/$agent_name"
        agent_description=$(extract_field description "$agent_file")

        jq -n \
          --arg name "$agent_name" \
          --arg description "$agent_description" \
          '{name: $name, description: $description, version: "1.0.0",
            type: "agent",
            tools: ["codebase", "edit/editFiles", "fetch", "search"]}' \
          > "$out/agents/$agent_name/plugin.json"

        marketplace_entries=$(jq -n \
          --argjson existing "$marketplace_entries" \
          --arg name "$agent_name" \
          --arg description "$agent_description" \
          '$existing + [{name: $name,
                          source: ("./agents/" + $name),
                          description: $description,
                          version: "1.0.0",
                          type: "agent"}]')
      done

      jq -n --argjson plugins "$marketplace_entries" \
        '{plugins: $plugins}' > "$out/marketplace.json"
    '';

  # Convert each ai-tools/agents/*.agent.md into a Codex custom-agent TOML file
  # ($CODEX_HOME/agents/<name>.toml: name, description, developer_instructions).
  # The markdown body becomes developer_instructions. The Claude tier alias in
  # `model:` (opus/sonnet/haiku) resolves through lib/model-tiers.nix to the
  # tier's floor slug (sol/terra/luna family); activation
  # (ensureCodexModelTiers) swaps each floor for the newest catalog slug of its
  # family when copying the agents into $CODEX_HOME/agents. An agent without
  # `model:` inherits the parent session's model. An unknown alias fails the
  # build rather than silently running on the parent's model. Effort and speed
  # are left unset here for the global dispatch policy. Copilot frontmatter (tools,
  # argument-hint) is dropped. The filename stem is the name: Codex spawns by
  # `name`, and some agents set a display name with spaces ("Ops Agent").
  codexAgentDir = let
    aliasSlugs = builtins.toJSON (builtins.mapAttrs (_: tier: modelTiers.openai.floor.${tier}) modelTiers.claudeAliasTier);
  in
    pkgs.runCommand "codex-agents" {
      nativeBuildInputs = [pkgs.jq pkgs.yq-go pkgs.remarshal];
      inherit aliasSlugs;
    } ''
      mkdir -p "$out"
      for agent_file in ${../../ai-tools/agents}/*.agent.md; do
        [ -f "$agent_file" ] || continue
        agent_name=$(basename "$agent_file" .agent.md)
        description=$(yq --front-matter=extract '.description // ""' "$agent_file")
        alias=$(yq --front-matter=extract '.model // ""' "$agent_file")
        slug=""
        if [ -n "$alias" ]; then
          slug=$(jq -rn --arg a "$alias" --argjson m "$aliasSlugs" '$m[$a] // ""')
          if [ -z "$slug" ]; then
            echo "codex-agents: $agent_file: unknown model alias '$alias' (add it to lib/model-tiers.nix)" >&2
            exit 1
          fi
        fi
        body=$(awk 'n >= 2 { print; next } /^---[[:space:]]*$/ { n++ }' "$agent_file")
        jq -n --arg name "$agent_name" --arg description "$description" \
          --arg model "$slug" --arg body "$body" \
          '{name: $name, description: $description}
            + (if $model == "" then {} else {model: $model} end)
            + {developer_instructions: $body}' \
          | remarshal -if json -of toml > "$out/$agent_name.toml"
      done
    '';

  codex = render "codex";
  copilot = render "copilot";
  claude = render "claude";
}
