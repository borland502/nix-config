# Agent CLI themes generated from chezmoi/dot_config/colors/monokai.toml.
# Both CLIs find these files by name; pick one with /theme, which saves the
# choice in that CLI's own mutable settings.
{lib}: let
  c = import ./colors.nix;
  name = "Monokai Spectrumish";

  channel = color: start: lib.fromHexString (builtins.substring start 2 color);
  hexByte = n: lib.toLower (lib.fixedWidthString 2 "0" (lib.toHexString n));
  # Blend `percent` of `top` over `bottom`, both "#rrggbb".
  mix = percent: top: bottom:
    "#"
    + lib.concatMapStrings
    (i: hexByte ((channel top i * percent + channel bottom i * (100 - percent)) / 100))
    [1 3 5];
  tint = percent: color: mix percent color c.base00;
  shimmer = color: mix 40 c.base07 color;

  green = c.base0B;
  red = c.base08;
  orange = c.base09;
  yellow = c.base0A;
  cyan = c.base0C;
  purple = c.base0D;
  inherit (c.extras) lavender;

  withShimmer = lib.concatMapAttrs (token: color: {
    ${token} = color;
    "${token}Shimmer" = shimmer color;
  });

  # Token names come from Claude Code's preset. It ignores unknown tokens and
  # takes any that are missing here from `base`.
  claude = {
    inherit name;
    base = "dark";
    overrides =
      withShimmer {
        claude = orange;
        inactive = c.base04;
        warning = yellow;
        promptBorder = c.base04;
        permission = purple;
        autoAccept = lavender;
        fastMode = orange;
      }
      // {
        claudeBlue_FOR_SYSTEM_SPINNER = cyan;
        claudeBlueShimmer_FOR_SYSTEM_SPINNER = shimmer cyan;

        text = c.base06;
        inverseText = c.base00;
        subtle = c.base03;
        suggestion = purple;
        remember = cyan;
        background = cyan;

        success = green;
        error = red;
        merged = purple;
        planMode = cyan;
        skill = lavender;
        bashBorder = red;
        ide = cyan;

        diffAdded = tint 25 green;
        diffRemoved = tint 25 red;
        diffAddedDimmed = tint 12 green;
        diffRemovedDimmed = tint 12 red;
        diffAddedWord = tint 45 green;
        diffRemovedWord = tint 45 red;

        userMessageBackground = c.base01;
        userMessageBackgroundHover = c.base02;
        composerSidebarBackground = c.extras.darkMidtone;
        bashMessageBackgroundColor = c.base01;
        memoryBackgroundColor = c.base01;
        selectionBg = c.base02;

        red_FOR_SUBAGENTS_ONLY = red;
        blue_FOR_SUBAGENTS_ONLY = cyan;
        green_FOR_SUBAGENTS_ONLY = green;
        yellow_FOR_SUBAGENTS_ONLY = yellow;
        purple_FOR_SUBAGENTS_ONLY = purple;
        orange_FOR_SUBAGENTS_ONLY = orange;
        pink_FOR_SUBAGENTS_ONLY = shimmer red;
        cyan_FOR_SUBAGENTS_ONLY = shimmer cyan;

        rate_limit_fill = purple;
        rate_limit_empty = c.base02;
        briefLabelYou = cyan;
        briefLabelClaude = orange;
      };
  };

  rule = scope: settings: {inherit scope settings;};
  fg = foreground: {inherit foreground;};

  # Codex themes cover syntax highlighting and diffs, not the rest of its UI.
  codex = {
    inherit name;
    settings = [
      {
        settings = {
          background = c.base00;
          foreground = c.base05;
          caret = c.base05;
          selection = c.base02;
          lineHighlight = c.base01;
        };
      }
      (rule "comment, punctuation.definition.comment" (fg c.base04 // {fontStyle = "italic";}))
      (rule "string, markup.inline.raw, markup.raw" (fg green))
      (rule "constant, constant.numeric, constant.language, variable.language" (fg orange))
      (rule "constant.character.escape, string.regexp, support" (fg cyan))
      (rule "keyword, storage, storage.type, storage.modifier" (fg c.base0E))
      (rule "keyword.operator, punctuation" (fg c.base04))
      (rule "entity.name.function, support.function, variable.function" (fg purple))
      (rule "entity.name.type, entity.name.class, entity.other.inherited-class, support.type, support.class" (fg yellow))
      (rule "variable, variable.other" (fg c.base06))
      (rule "variable.parameter" (fg orange))
      (rule "entity.name.tag" (fg red))
      (rule "entity.other.attribute-name, meta.mapping.key string, support.type.property-name" (fg purple))
      (rule "markup.heading, entity.name.section" (fg yellow // {fontStyle = "bold";}))
      (rule "markup.bold" {fontStyle = "bold";})
      (rule "markup.italic" {fontStyle = "italic";})
      (rule "markup.underline.link" (fg cyan))
      (rule "markup.inserted, diff.inserted" (fg green // {background = tint 25 green;}))
      (rule "markup.deleted, diff.deleted" (fg red // {background = tint 25 red;}))
      (rule "markup.changed, diff.changed" (fg yellow))
      (rule "invalid" (fg c.base00 // {background = red;}))
    ];
  };
in {
  slug = "monokai-spectrumish";
  claude = builtins.toJSON claude;
  codex = lib.generators.toPlist {escape = true;} codex;
}
