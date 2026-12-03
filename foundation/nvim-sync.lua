local M = {}
local foundation = vim.fn.fnamemodify(debug.getinfo(1, "S").source:sub(2), ":h")

-- Run before init.lua, including Lazy's first-time clone/build phase. Otherwise
-- background installs can outlive that process and race the parser sync phase.
function M.prepare()
  local pins = vim.json.decode(table.concat(vim.fn.readfile(foundation .. "/nvim/lazy-lock.json"), "\n"))
  vim.api.nvim_create_autocmd("User", {
    pattern = "LazyPlugins",
    callback = function()
      local plugins = require("lazy.core.config").plugins
      -- Initial installs resolve imports in rounds. Lazy rewrites its lock after
      -- each round, so restore managed pins before each newly resolved checkout.
      local lock = require("lazy.manage.lock")
      lock.load()
      for name, pin in pairs(pins) do
        if plugins[name] then
          lock.lock[name] = pin
        end
      end
      local plugin = plugins["nvim-treesitter"]
      if plugin then
        plugin.build = false
        plugin.config = function(_, config)
          require("nvim-treesitter").setup(config)
        end
      end
    end,
  })
end

local function sync()
  local plugin = require("lazy.core.config").plugins["nvim-treesitter"]
  if not plugin then
    return -- Respect an explicitly disabled plugin.
  end
  local opts = require("lazy.core.plugin").values(plugin, "opts", false)
  require("lazy").load({ plugins = { "nvim-treesitter" } })
  local ts = require("nvim-treesitter")
  local config = require("nvim-treesitter.config")
  local parsers = require("nvim-treesitter.parsers")
  local revisions = config.get_install_dir("parser-info")
  local repair = {}
  for _, lang in ipairs(ts.get_installed("parsers")) do
    if parsers[lang] and not vim.uv.fs_stat(revisions .. "/" .. lang .. ".revision") then
      repair[#repair + 1] = lang
    end
  end
  -- Older installations can have a parser binary but no revision metadata.
  if #repair > 0 then
    assert(ts.install(repair, { force = true, summary = true }):wait(300000), "Parser repair failed")
  end
  assert(ts.install(opts.ensure_installed or {}, { summary = true }):wait(300000), "Parser installation failed")
  -- update compares revisions, so an unchanged parser is never rebuilt.
  local managed = vim.tbl_filter(function(lang)
    return parsers[lang] ~= nil
  end, ts.get_installed())
  if #managed > 0 then
    assert(ts.update(managed, { summary = true }):wait(300000), "Parser update failed")
  end
end

function M.sync()
  local ok, err = xpcall(sync, debug.traceback)
  if not ok then
    vim.api.nvim_err_writeln(err)
    vim.cmd("cquit 1")
  end
end

return M
