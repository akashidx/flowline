# encoding: UTF-8
# frozen_string_literal: true
#
# Flowline 3.2 • instance percentages, model-space export and checked return.
# Self-contained SketchUp plug-in. Export and preflight never modify the model.
require 'sketchup.rb' if defined?(::Sketchup)
require 'csv'
require 'json'
require 'digest/sha2'

module FlowlineSWMM
  module ResultsBridge
    extend self
    TITLE = 'Flowline • SWMM'.freeze
    DICT = 'Flowline_SWMM'.freeze
    UNITS = %w[UNKNOWN CFS GPM MGD CMS LPS MLD].freeze
    STOPS = [[25, 71, 127], [11, 170, 157], [244, 142, 48]].freeze
    SCALE = 0.0254
    MAX_FACES = 500_000
    MARKER = / ~SU3\.([a-f0-9]{20})\.([a-f0-9]{16})\.([a-f0-9]{24})\.([a-f0-9]{24})\z/.freeze
    STATUS = {
      'ok' => ['已核对 · 顶层实例', 'Verified · top-level instance'],
      'painted' => ['已核对 · 面材质可能遮挡实例颜色', 'Verified · finishes can mask colour'],
      'nested' => ['嵌套路径 · 预览和顶层属性', 'Nested · preview and parent attributes'],
      'container' => ['含子对象 · 预览和属性', 'Container · preview and attributes'],
      'loose' => ['未分组面 · 仅预览', 'Loose faces · preview only'],
      'locked' => ['路径已锁定 · 仅预览', 'Locked path · preview only'],
      'legacy' => ['旧 CSV 无几何校验 · 仅预览', 'No geometry check · preview only'],
      'bad' => ['编号、名称或数值无效', 'Invalid ID, name or peak'],
      'duplicate_row' => ['CSV 中重复的编号或路径', 'Duplicate CSV ID or path'],
      'duplicate_model' => ['旧名称匹配不唯一', 'Ambiguous name match'],
      'missing' => ['未找到可见的原始实例路径', 'Source path missing or invisible'],
      'project' => ['项目不符 · 已跳过', 'Different project · skipped'],
      'revision' => ['保存版本已变 · 请重新导出', 'Saved revision changed · re-export'],
      'geometry' => ['几何或来源参数已变化', 'Geometry or source parameters changed'],
      'token' => ['回传标记缺失或损坏', 'Missing or malformed return key'],
      'renamed' => ['路径名称已变化 · 请确认来源', 'Source renamed · verify the project']
    }.freeze

    def zh?
      ::Sketchup.get_locale.to_s.downcase.start_with?('zh')
    end

    def tr(zh, en)
      zh? ? zh : en
    end

    def utf(value)
      value.to_s.encode(Encoding::UTF_8).gsub(/[[:cntrl:]]+/, ' ').strip
    end

    def digest(value, size = 24)
      ::Digest::SHA256.hexdigest(value)[0, size]
    end

    # A project key survives normal saves at the same file location. A separate
    # saved-revision key disallows stale results after Save As or a changed save.
    def project(model)
      path = utf(model.path).tr('\\', '/')
      revision = utf(model.guid)
      raise '缺少项目 GUID / Missing model GUID' if revision.empty?
      saved = !path.empty?
      path = path.downcase if ::RUBY_PLATFORM.match?(/mswin|mingw/i)
      identity = saved ? "file:#{path}" : "transient:#{revision}:#{model.object_id}"
      {
        'id' => digest(identity, 20), 'revision' => digest(revision, 16),
        'title' => utf(model.title), 'saved' => saved,
        'scope' => saved ? 'savedPath' : 'currentSession'
      }
    end

    def instance?(obj)
      obj.is_a?(::Sketchup::Group) || obj.is_a?(::Sketchup::ComponentInstance)
    end

    def instance_label(obj)
      group = obj.is_a?(::Sketchup::Group)
      name = utf(obj.name)
      name = utf(obj.definition.name) if name.empty? && !group
      name.empty? ? (group ? 'Group' : 'ComponentInstance') : name
    end

    def pid(obj)
      value = obj.persistent_id
      raise '模型缺少稳定编号 / Missing persistent entity ID' unless value.is_a?(Integer) && value.positive?
      value.to_s
    end

    def visible?(obj)
      return false unless obj.valid? && !obj.hidden?
      layer = obj.layer
      while layer
        return false unless layer.visible?
        layer = layer.respond_to?(:folder) ? layer.folder : nil
      end
      true
    end

    def face_visible?(model, path, face)
      # Only use this API with a leaf face. Some older versions do not
      # support a group or component as the last element of a path.
      visible?(face) && (!model.respond_to?(:drawing_element_visible?) ||
                          model.drawing_element_visible?(path + [face]))
    end

    def material_info(material)
      return nil unless material
      color = material.color
      { 'name' => utf(material.name),
        'rgb' => [color.red, color.green, color.blue],
        'opacity' => material.alpha.to_f.round(6) }
    end

    def descriptor(obj)
      {
        'pid' => pid(obj), 'name' => instance_label(obj),
        'type' => obj.is_a?(::Sketchup::Group) ? 'group' : 'component',
        'definition' => utf(obj.definition.name), 'tag' => utf(obj.layer.name),
        'locked' => !!obj.locked?, 'material' => material_info(obj.material),
        'matrix' => obj.transformation.to_a.map(&:to_f)
      }
    end

    def abbreviated(label)
      # After percent-encoding a split zone and its source must still fit the
      # existing INP comment. Preserve a readable prefix and leaf when long.
      label = label.gsub(' ~SU3.', ' SU3.')
      label = 'SU ' + label if label.match?(/\A[=+@-]/)
      return label if label.bytesize <= 88
      left = label.each_char.first(9).join
      right = label.reverse.each_char.first(11).join.reverse
      left + '…' + right
    end

    def inherited_imperv(path)
      path.reverse_each do |obj|
        raw = obj.get_attribute(DICT, 'imperv')
        next if raw.nil?
        value = Float(raw, exception: false)
        unless value && value.finite? && value.between?(0,100)
          raise "不透水率须为 0–100% / Invalid imperviousness • #{instance_label(obj)}"
        end
        return value
      end
      nil
    end

    def mirrored?(transform)
      m = transform.to_a.map(&:to_f)
      d = m[0]*(m[5]*m[10]-m[9]*m[6]) - m[4]*(m[1]*m[10]-m[9]*m[2]) + m[8]*(m[1]*m[6]-m[5]*m[2])
      unless d.finite? && !d.zero? && m[15].finite? && !m[15].zero?
        raise '模型包含退化变换 / Singular instance transform'
      end
      (d * m[15]).negative?
    end

    def metres(p, transform)
      v = p.transform(transform)
      [v.x, v.y, v.z].map do |q|
        n = (q.to_f * SCALE).round(9)
        raise '坐标无效 / Invalid coordinate' unless n.finite? && n.abs <= 1e12
        n.zero? ? 0.0 : n
      end
    end

    def xy_area(a, b, c)
      ((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))*0.5
    end

    def register_material(material, palette, ids)
      return nil unless material
      return ids[material] if ids.key?(material)
      index = palette.length
      ids[material] = index
      palette << material_info(material)
      index
    end

    # Stable under reordering of definition.entities and cyclic rotations of
    # triangle indices. Winding, world coordinates, face IDs and finishes matter.
    def build_zone(ctx, path, transform, faces, has_children)
      chain = path.map { |obj| descriptor(obj) }
      ids = chain.map { |node| node['pid'] }
      source_id = digest('SU3:' + (ids.empty? ? 'root' : ids.join('/')))
      full = chain.empty? ? 'Surface' : chain.map { |node| node['name'] }.join(' / ')
      key = abbreviated(full)
      imperv = inherited_imperv(ctx[:inspect_percent] ? path.drop(1) : path)
      flipped = mirrored?(transform)
      points = []
      indices = {}
      triangles = []
      palette = []
      mats = {}
      runs = []
      stamp = ::Digest::SHA256.new
      # If only an abbreviated name travels in the CSV, keep its unabridged
      # original in the check too, so equal prefixes and suffixes can't match.
      stamp.update(JSON.generate([source_id, imperv, full == key ? nil : full]))
      inherited = path.reverse_each.lazy.map(&:material).find(&:itself)
      inherited_id = register_material(inherited, palette, mats)
      up = down = 0.0
      painted = false
      faces.sort_by { |f| pid(f) }.each do |face|
        mesh = face.mesh(0)
        world = mesh.points.map { |p| metres(p, transform) }
        start = triangles.length
        front = register_material(face.material, palette, mats)
        back = register_material(face.back_material, palette, mats)
        painted ||= !front.nil? || !back.nil?
        feature = []
        mesh.polygons.each do |poly|
          unless poly.length == 3 && poly.all? { |n| n.is_a?(Integer) && !n.zero? && n.abs <= world.length }
            raise "网格三角面无效 / Invalid triangulation • #{full}"
          end
          tri = poly.map { |n| world.fetch(n.abs-1) }
          tri.reverse! if flipped
          area = xy_area(*tri)
          area.positive? ? up += area : down -= area
          feature << tri.rotate(tri.index(tri.min))
          triangles << tri.map do |p|
            indices.fetch(p) do
              i = points.length
              points << p
              indices[p] = i
            end
          end
          ctx[:triangles] += 1
          if ctx[:triangles] > MAX_FACES
            raise '三角面过多，请选择更少的分区。 / Too many triangles. Select fewer groups.'
          end
        end
        next if start == triangles.length
        stamp.update(JSON.generate([pid(face), feature.sort,
                                    front && palette[front], back && palette[back]]))
        runs << { 'pid' => pid(face), 'first' => start, 'count' => triangles.length - start,
                  'front' => front, 'back' => back, 'inherited' => inherited_id }
      end
      if triangles.empty? || (up + down) < 1e-8
        ctx[:omitted] += 1
        return
      end
      geo = stamp.hexdigest[0,24]
      identity = ctx[:project]
      token = [identity['id'], identity['revision'], source_id, geo].join('.')
      label = "#{key} ~SU3.#{token}"
      if ctx[:objects].key?(source_id)
        raise "路径冲突 / Duplicate instance path • #{full}"
      end
      zone = {
        'name' => label, 'vertices' => points, 'faces' => triangles, 'imperv' => imperv,
        'sketchup' => {
          'label' => full, 'sourceId' => source_id, 'pidPath' => ids, 'geometry' => geo,
          'instancePath' => chain, 'worldMatrix' => transform.to_a.map(&:to_f),
          'mirrored' => flipped, 'materials' => palette, 'faceRuns' => runs,
          'projectedUpM2' => up, 'projectedDownM2' => down
        }
      }
      ctx[:objects][source_id] = {
        zone: zone, path: path, label: full, display: key, key: source_id, stamp: geo,
        has_children: has_children, painted: painted, bound: path.first,
        locked: chain.any? { |item| item['locked'] },
        state: digest(JSON.generate(chain))
      }
    end

    def walk(ctx, entities, path, transform, ancestors)
      raise '嵌套超过 48 层 / More than 48 nesting levels' if path.length > 48
      faces = []
      children = []
      has_children = false
      entities.each do |obj|
        next unless obj.valid?
        if instance?(obj)
          # Native SKP copies contain a separately tagged analysis mesh.
          # Exclude the entire overlay from site export and peak matching
          # even when the analysis tag is currently visible or selected.
          next if obj.is_a?(::Sketchup::Group) && obj.get_attribute(DICT, 'role') == 'analysis_overlay'
          has_children = true
          next if path.empty? && ctx[:selection] && !ctx[:selection].include?(obj)
          unless visible?(obj)
            ctx[:hidden] += 1
            next
          end
          children << obj
        elsif obj.is_a?(::Sketchup::Face)
          next if path.empty? && ctx[:selection]
          if face_visible?(ctx[:model], path, obj)
            faces << obj
          else
            ctx[:hidden] += 1
          end
        elsif obj.is_a?(::Sketchup::Image)
          has_children = true
        end
      end
      build_zone(ctx, path, transform, faces, has_children) unless faces.empty?
      children.sort_by { |obj| pid(obj) }.each do |obj|
        definition = obj.definition
        raise '循环组件引用 / Recursive component' if ancestors.include?(definition)
        ctx[:instances] += 1
        raise '实例过多 / Too many instances' if ctx[:instances] > 100_000
        # Read-only access. Group#entities, make_unique and definition edits
        # can affect shared definitions and must not be used in this bridge.
        walk(ctx, definition.entities, path + [obj], transform * obj.transformation, ancestors + [definition])
      end
    end

    def capture(model, selected = false, inspect_percent = false)
      raise '请退出组和组件编辑模式 / Exit group and component editing first' if model.active_path
      picked = selected ? model.selection.to_a.select { |obj| instance?(obj) } : nil
      if selected && picked.empty?
        raise '请选中顶层组或组件 / Select one or more top-level groups or components'
      end
      ctx = { model: model, project: project(model), objects: {}, selection: picked, inspect_percent: inspect_percent,
              triangles: 0, omitted: 0, hidden: 0, instances: 0 }
      walk(ctx, model.entities, [], ::Geom::Transformation.new, [])
      ctx
    end

    def document(model, selected = false)
      ctx = capture(model, selected)
      zones = ctx[:objects].values.map { |obj| obj[:zone] }
      raise '未找到有效的可见地表 / No visible projected surfaces' if zones.empty?
      {
        'format' => 'SWMM-Site/1', 'source' => 'sketchup-ruby', 'units' => 'm',
        'project' => ctx[:project], 'zones' => zones,
        'sketchup' => {
          'schema' => 'Flowline-SU/3', 'scope' => selected ? 'selectedRoots' : 'visible',
          'sourceUnits' => 'inch', 'matrixUnits' => 'inch', 'matrixOrder' => 'columnMajor',
          'lengthScale' => SCALE, 'coordinates' => 'model-world-Z-up', 'displayLengthUnit' =>
            (model.options['UnitsOptions']['LengthUnit'] if model.respond_to?(:options)),
          'precisionMetres' => 1e-9, 'zoneCount' => zones.length,
          'triangleCount' => zones.sum { |z| z['faces'].length }, 'skippedVertical' => ctx[:omitted],
          'hiddenBranchesAndFaces' => ctx[:hidden], 'visibleInstances' => ctx[:instances]
        }
      }
    end

    def export_file(model, path, selected = false)
      data = document(model, selected)
      payload = JSON.generate(data)
      File.open(path, 'wbx') { |f| f.write(payload) }
      data
    end

    def export_dialog(selected = false)
      model = ::Sketchup.active_model
      return unless model
      path = ::UI.savepanel(tr('导出可见场地 JSON', 'Export visible site JSON'), nil, 'Flowline-Site.json')
      return unless path
      path += '.json' unless File.extname(path).downcase == '.json'
      raise '活动项目已变化 / Active project changed' unless ::Sketchup.active_model.equal?(model)
      data = export_file(model, path, selected)
      stats = data['sketchup']
      n, f, s = stats.values_at('zoneCount', 'triangleCount', 'skippedVertical')
      ::UI.messagebox(tr("已导出 #{n} 个分区、#{f} 个三角面，已跳过 #{s} 个无水平投影对象。\n" \
                         "在 Flowline 场地页按 1 倍导入 JSON。请核对重叠投影、坡度、汇流宽度和出口。保持本模型版本不变，回传时使用原始峰值 CSV。",
                         "Exported #{n} zones and #{f} triangles. #{s} objects had no horizontal footprint.\n" \
                         'Import the JSON at scale 1 in Flowline. Verify overlaps, slope, widths and outlets. Keep this model revision and return the original peak CSV.'))
    rescue Errno::EEXIST
      ::UI.messagebox(tr('目标已存在，请另选文件名。', 'Destination already exists. Choose a new filename.'))
    rescue StandardError => err
      ::UI.messagebox(err.message)
    end


    def read_csv(path)
      data = File.binread(path).force_encoding(Encoding::UTF_8)
      raise '请使用 UTF-8 CSV / Use UTF-8 CSV' unless data.valid_encoding?
      parsed = CSV.parse(data.sub(/\A\uFEFF/, ''), skip_blanks: true)
      fields = (parsed.shift || []).map { |s| s.to_s.strip.downcase }
      unless %w[id name value].all? { |s| fields.count(s) == 1 }
        raise '请输入唯一的 id,name,value 列 / CSV requires unique id,name,value columns'
      end
      rows = parsed.map do |cells|
        record = fields.zip(cells).to_h
        id = record['id'].to_s.strip
        name = record['name'].to_s.strip
        raw = record['value'].to_s.strip
        amount = Float(raw, exception: false)
        valid = cells.length == fields.length && !id.empty? && !name.empty? &&
          !id.match?(/[[:cntrl:]]/) && !name.match?(/[[:cntrl:]]/) &&
          raw.match?(/\A[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?\z/) &&
          amount && amount.finite? && amount >= 0.0
        m = MARKER.match(name)
        { id: id, name: name, display: m ? m.pre_match : name, raw: raw, value: valid ? amount : nil,
          token: m&.captures, error: nil }
      end
      raise 'CSV 没有数据 / Empty CSV' if rows.empty?
      ids = rows.map { |r| r[:id].downcase }.tally
      targets = rows.map { |r| r[:token] ? r[:token][2] : r[:name] }.tally
      signed = rows.any? { |r| r[:token] }
      rows.each do |r|
        token = r[:token]
        if !r[:value]
          r[:error] = 'bad'
        elsif ids[r[:id].downcase] > 1 || targets[token ? token[2] : r[:name]] > 1
          r[:error] = 'duplicate_row'
        elsif !token && (signed || r[:name].include?('~SU3'))
          r[:error] = 'token'
        end
      end
      unit = File.basename(path)[/-peaks-(CFS|GPM|MGD|CMS|LPS|MLD)\.csv\z/i, 1]
      [rows, unit ? unit.upcase : 'UNKNOWN']
    end

    def rgb(value, lo, hi)
      q = hi > lo ? (12.0 * ((value-lo)/(hi-lo))).round / 6.0 : 1.0
      a = q < 1 ? 0 : 1
      STOPS[a].zip(STOPS[a+1]).map { |x,y| (x+(q-a)*(y-x)).round }
    end

    def match(row, ctx, named)
      return [row[:error], nil] if row[:error]
      unless row[:token]
        # Existing C API and older Blender CSVs contain names only. A unique
        # match may be viewed, but can never be applied persistently.
        label = row[:name]
        candidates = named[label] || []
        base = label.sub(/ \((?:[2-9]|[1-9]\d+)\)\z/, '')
        return ['duplicate_model', nil] if candidates.size > 1 || (label != base && (named[base] || []).size > 1)
        return ['missing', nil] if candidates.empty?
        return ['legacy', candidates.first]
      end
      project_id, revision, source_id, geometry = row[:token]
      return ['project', nil] if project_id != ctx[:project]['id']
      obj = ctx[:objects][source_id]
      return ['missing', nil] unless obj
      return ['geometry', nil] unless obj[:stamp] == geometry
      return ['revision', nil] unless revision == ctx[:project]['revision']
      return ['renamed', nil] unless row[:display] == obj[:display]
      return ['loose', obj] if obj[:path].empty?
      return ['locked', obj] if obj[:locked]
      return ['nested', obj] if obj[:path].length > 1
      return ['container', obj] if obj[:has_children]
      [obj[:painted] ? 'painted' : 'ok', obj]
    end

    def preflight(model, rows)
      ctx = capture(model)
      named = ctx[:objects].values.group_by { |obj| obj[:label] }
      items = rows.map do |row|
        status, obj = match(row, ctx, named)
        actions = []
        stamp = nil
        if obj
          actions << 'preview'
          actions << 'attributes' if %w[ok painted nested container].include?(status)
          actions << 'colour' if %w[ok painted].include?(status)
          current = obj[:bound]&.get_attribute(DICT, "result.#{obj[:key]}")
          stamp = [ctx[:project]['id'], ctx[:project]['revision'], obj[:key], obj[:stamp], obj[:state], current]
        end
        row.merge(status: status, object: obj, stamp: stamp, actions: actions,
                  display_name: obj ? obj[:label] : row[:display])
      end
      matched = items.select { |r| r[:object] }
      low, high = matched.map { |r| r[:value] }.minmax
      matched.each { |r| r[:rgb] = rgb(r[:value], low, high) }
      { rows: rows, items: items, model: model, low: low, high: high, project: ctx[:project] }
    end

    def checked_items(plan, indexes, model, action = 'preview')
      unless plan[:model].equal?(model) && indexes.is_a?(Array) && !indexes.empty? &&
             indexes.all? { |i| i.is_a?(Integer) && i.between?(0,plan[:items].size-1) }
        raise '请在原模型中选择有效行 / Use valid rows in the original model'
      end
      fresh = preflight(model, plan[:rows])
      indexes.uniq.map do |i|
        old = plan[:items].fetch(i)
        now = fresh[:items].fetch(i)
        unless old[:actions].include?(action) && now[:actions].include?(action) &&
               now[:stamp] == old[:stamp] && now[:status] == old[:status] &&
               now[:rgb] == old[:rgb] && now[:value] == old[:value]
          raise '模型或匹配结果已变化，操作已停止。请重新核对。 / Model or matches changed. Reopen the CSV.'
        end
        now
      end
    end

    def apply(plan, indexes, unit, paint, model)
      raise '请指定流量单位 / Select flow units' unless UNITS.include?(unit) && unit != 'UNKNOWN'
      action = paint ? 'colour' : 'attributes'
      items = checked_items(plan, indexes, model, action)
      raise '无法开始撤销事务 / Cannot start Undo operation' unless model.start_operation(TITLE, true)
      begin
        palette = {}
        items.each do |r|
          source = r[:object]
          # Top-level owner only. For nested/shared paths, store separate
          # records on each outer occurrence, never on a shared child.
          target = source.fetch(:bound)
          hex = r[:rgb].map { |c| '%02X' % c }.join
          if paint
            mat = palette[hex]
            unless mat
              title = model.materials.unique_name("Flowline #{hex}")
              mat = model.materials.add(title)
              mat.color = ::Sketchup::Color.new(*r[:rgb])
              palette[hex] = mat
            end
            target.material = mat
          end
          result = { 'id' => r[:id], 'name' => r[:display_name], 'value' => r[:value],
                     'units' => unit, 'metric' => 'peak_runoff', 'rgb' => "##{hex}",
                     'binding' => r[:token].join('.'), 'pidPath' => source[:zone]['sketchup']['pidPath'] }
          target.set_attribute(DICT, "result.#{source[:key]}", JSON.generate(result))
          if source[:path].length == 1
            %w[id name value units metric rgb].each { |k| target.set_attribute(DICT, k, result[k]) }
          end
        end
        raise '无法提交 / Could not commit' unless model.commit_operation
      rescue StandardError
        model.abort_operation
        raise
      end
      items.length
    end

    # Tool drawing uses already transformed world coordinates. The user can
    # compare nested occurrences without introducing new faces or materials.
    class Preview
      def initialize(model, items, unit)
        @model = model
        @active = false
        @batches = items.map do |r|
          source = r[:object]
          zone = source[:zone]
          world = zone['vertices'].map { |p| ::Geom::Point3d.new(*p.map { |v| v / SCALE }) }
          vertices = zone['faces'].flat_map { |tri| tri.map { |i| world.fetch(i) } }
          mid = (0..2).map do |j|
            lo, hi = zone['vertices'].map { |v| v[j] }.minmax
            (lo + hi) / (2.0 * SCALE)
          end
          txt = format('%s   %.5g %s', r[:id], r[:value], unit == 'UNKNOWN' ? '' : unit)
          [source[:path], source[:path].map { |x| x.transformation.to_a }, vertices,
           ::Geom::Point3d.new(*mid), ::Sketchup::Color.new(*r[:rgb]), txt]
        end
      end

      def activate
        @active = true
        ::Sketchup.set_status_text('Flowline · Esc 或单击退出预览 / Esc or click to end preview')
        @model.active_view.invalidate
      end

      def active?
        @active
      end

      def deactivate(view)
        @active = false
        view.invalidate
      end

      def onCancel(_reason, _view)
        @model.tools.pop_tool if @active
      end

      def onLButtonDown(*)
        @model.tools.pop_tool if @active
      end

      def draw(view)
        return unless @active && ::Sketchup.active_model.equal?(@model)
        toward = view.camera.direction.reverse
        @batches.each do |path, transforms, points, center, color, text|
          next unless path.each_with_index.all? { |obj,i| ResultsBridge.visible?(obj) && obj.transformation.to_a == transforms[i] }
          offset = view.pixels_to_model(0.7, center)
          view.drawing_color = color
          points.each_slice(9000) do |batch|
            view.draw(GL_TRIANGLES, batch.map { |p| p.offset(toward, offset) })
          end
          view.draw_text(view.screen_coords(center), text, color: 'black', size: 11)
        end
      end
    end

    def page(plan, unit, filename, zh)
      rows = plan[:items].map do |r|
        r.slice(:id,:raw,:status,:rgb,:actions).merge(name:r[:display_name],source:r[:token]&.at(2))
      end
      packet = JSON.generate(rows: rows, status: STATUS, unit: unit, units: UNITS,
                             filename: filename, zh: zh, lo: plan[:low], hi: plan[:high],
                             project: plan[:project]).gsub('<') { '\u003c' }
      <<~'HTML'.sub('__INITIAL_STATE__') { packet }
        <!doctype html><html><head><meta charset="UTF-8">
        <meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
        <style>
          *{box-sizing:border-box}body{margin:0;background:#f4f8fa;color:#173849;font:13px/1.45 'Segoe UI','Microsoft YaHei UI',sans-serif;display:flex;flex-direction:column;height:100vh;font-variant-numeric:tabular-nums}
          header,main>div,footer,.legend{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
          header{color:#fff;background:#113046;padding:12px 18px}header b{font-size:17px}header small{color:#a9d5dc}
          h1{font-size:18px;margin:0}main,footer,.note,.legend{padding:10px 16px}
          button,select{color:inherit;cursor:pointer;font:inherit;font-weight:500;padding:6px 10px;border:1px solid #c7d8df;border-radius:6px;background:#fff}
          header button{background:#173e59;border-color:#4b748a}button:disabled{cursor:default;opacity:.45}button:not(:disabled):hover{border-color:#1e9d98}
          .primary{background:#087e78;color:white;border-color:#087e78}
          .grow{flex:1}#summary{color:#226b63;font-weight:550;margin-top:6px}#file{color:#668090;max-width:66%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
          .table{flex:1;min-height:100px;margin:0 16px;overflow:auto;border-radius:8px;background:white;border:1px solid #d7e4e9}
          table{width:100%;border-collapse:separate;border-spacing:0}td,th{text-align:left;padding:8px 9px;vertical-align:middle;border-bottom:1px solid #e5edf0}th{font-size:12px;color:#567483;position:sticky;top:0;background:#f0f6f8}td{overflow-wrap:anywhere}
          td:first-child{width:32px}td:nth-child(3){min-width:105px;max-width:260px}td:last-child{max-width:240px}td:nth-child(4),th:nth-child(4){text-align:right}td:nth-child(4).peak{white-space:nowrap}
          td code{display:block;font:11px/1.5 Consolas,monospace;color:#647e8f}input{accent-color:#087e78}
          .ok{color:#087e78}.skip{color:#b74936}.warn{color:#96601e}
          i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px}.legend{color:#527083;padding-bottom:4px}
          .bar{width:140px;height:8px;border-radius:9px;background:linear-gradient(90deg,#19477f,#0baa9d,#f48e30)}
          .note{line-height:1.55;color:#526f7e;font-size:12px}.note strong{display:block;color:#885725}
          footer{border-top:1px solid #dbe7ec;background:#fff;gap:7px}#picked{font-size:12px;color:#47677a}
        </style></head>
        <body><header><b>Flowline</b><small>SWMM 5.1 · SketchUp</small><div class="grow"></div><button id="lang"></button></header>
        <main><div><h1 id="title"></h1><span id="file"></span><div class="grow"></div><label id="unitLabel" for="unit"></label><select id="unit"></select></div>
        <div id="summary"></div></main>
        <div class="table"><table><thead><tr><th><input id="all" type="checkbox"></th><th>ID</th><th id="name"></th><th id="value"></th><th id="status"></th></tr></thead><tbody id="list"></tbody></table></div>
        <div class="legend"><span id="range"></span><span id="low"></span><span class="bar"></span><span id="high"></span></div>
        <div class="note"><strong id="alert"></strong><span id="notice"></span></div>
        <footer><span id="picked"></span><div class="grow"></div><button id="preview"></button><button id="attributes"></button><button id="colour" class="primary"></button></footer>
        <script id="packet" type="application/json">__INITIAL_STATE__</script>
        <script>
        'use strict';
        const $=name=>document.getElementById(name), data=JSON.parse($('packet').textContent);
        const put=(key,val)=>$(key).textContent=val;
        const t=(a,b)=>data.zh?a:b;
        const rows=data.rows, ready=rows.filter(r=>r.rgb), picked=new Set();
        const fmt=x=>x===null?'–':Number(x).toLocaleString('en-US',{maximumSignificantDigits:7});
        const actions={preview:['临时预览','Preview'],attributes:['仅写属性','Attributes only'],colour:['实例着色与属性','Colour & attributes']};
        let busy=false;
        rows.forEach((r,i)=>{if(r.rgb)picked.add(i)});
        const selected=action=>Array.from(picked).filter(i=>rows[i].actions.includes(action));
        function sync(){
          $('all').checked=ready.length>0&&picked.size===ready.length;
          $('all').indeterminate=picked.size>0&&picked.size<ready.length;
          $('all').disabled=!ready.length||busy;
          put('picked',t('已选 '+picked.size+' 项',picked.size+' selected'));
          for(const k of Object.keys(actions)){
            const n=selected(k).length;
            $(k).disabled=!n||busy||(k!=='preview'&&$('unit').value==='UNKNOWN');
            put(k,t(...actions[k])+' · '+n);
          }
        }
        function render(){
          document.documentElement.lang=t('zh-CN','en');
          put('lang',t('English','简体中文'));put('title',t('峰值回传核对','Peak runoff review'));
          put('file',data.filename);$('file').title=data.filename;
          put('summary',(data.project.title||t('未保存模型','Unsaved model'))+'  ·  '+data.project.id.slice(0,8)+'   /   '+
            t(rows.length+' 行，'+ready.length+' 行可预览，跳过 '+(rows.length-ready.length)+' 行',rows.length+' rows · '+ready.length+' can be previewed · '+(rows.length-ready.length)+' skipped'));
          put('unitLabel',t('流量单位','Flow units'));
          const last=$('unit').value||data.unit;$('unit').textContent='';
          data.units.forEach(s=>$('unit').add(new Option(s==='UNKNOWN'?t('未指定','Unspecified'):s,s)));
          $('unit').value=last;$('unit').onchange=sync;$('unit').disabled=data.unit!=='UNKNOWN';
          $('all').title=t('选中可预览项','Select all previewable rows');
          put('name',t('来源路径','Source path'));put('value',t('峰值','Peak'));put('status',t('核对结果','Status'));
          const body=$('list');body.textContent='';
          rows.forEach((r,i)=>{
            const row=body.insertRow(),cb=document.createElement('input');
            cb.type='checkbox';cb.checked=picked.has(i);cb.disabled=!r.rgb;cb.setAttribute('aria-label',r.name||r.id);
            cb.onchange=()=>{if(cb.checked)picked.add(i);else picked.delete(i);sync()};row.insertCell().appendChild(cb);
            row.insertCell().textContent=r.id;
            const label=row.insertCell();
            if(r.rgb){const dot=document.createElement('i');dot.style.backgroundColor='rgb('+r.rgb.join(',')+')';label.appendChild(dot)}
            label.appendChild(document.createTextNode(r.name));
            if(r.source){const id=document.createElement('code');id.textContent=r.source.slice(0,10);id.title=r.source;label.appendChild(id)}
            const value=row.insertCell();value.textContent=r.rgb?fmt(r.raw):r.raw;value.title=r.raw;if(r.rgb)value.className='peak';
            const state=row.insertCell();state.textContent=data.status[r.status][data.zh?0:1];
            state.className=!r.rgb?'skip':r.status==='ok'?'ok':'warn';
          });
          put('range',t('可预览项峰值范围','Peak range'));put('low',fmt(data.lo));put('high',fmt(data.hi));
          put('alert',rows.some(r=>r.status==='legacy')?t('旧格式没有项目和几何校验。只可临时预览，请核实来源。','Legacy rows have no project or geometry check. Preview only. Verify the source.'):
            rows.some(r=>r.status==='painted')?t('面材质可能遮挡实例颜色。预览可查看所有已匹配结果。','Face finishes may mask instance colour. Preview shows matched results.'):'');
          put('notice',t('按钮数字为可执行项数。嵌套路径的属性写入顶层实例。永久着色仅作用于已核实的顶层叶实例。单位只作标记。用副本操作，Esc 退出预览，Ctrl+Z 撤销写入。',
            'Counts show eligible rows. Nested records are stored on their outer instance. Only verified top-level leaves can be painted. Units label the values. Work on a copy. Esc ends preview. Ctrl+Z undoes a write.'));
          sync();
        }
        $('lang').onclick=()=>{data.zh=!data.zh;render()};
        $('all').onchange=()=>{const on=$('all').checked;picked.clear();if(on)rows.forEach((r,i)=>{if(r.rgb)picked.add(i)});render()};
        window.flowReady=()=>{busy=false;sync()};
        Object.keys(actions).forEach(k=>$(k).onclick=()=>{
          const ids=selected(k);if(!ids.length||busy)return;
          busy=true;sync();window.sketchup.flow_run(k,$('unit').value,JSON.stringify(ids),data.zh);
        });render();
        </script></body></html>
      HTML
    end

    def open_dialog
      if @dialog && @dialog.visible?
        @dialog.bring_to_front
        return
      end
      model = ::Sketchup.active_model
      return unless model
      path = ::UI.openpanel(tr('选择 Flowline 峰值 CSV','Choose a Flowline peak CSV'), nil, 'CSV (*.csv)|*.csv||')
      return unless path
      rows, unit = read_csv(path)
      plan = preflight(model, rows)
      dialog = ::UI::HtmlDialog.new(
        dialog_title: TITLE, scrollable: true, resizable: true, width: 910, height: 620,
        min_width: 640, min_height: 460, style: ::UI::HtmlDialog::STYLE_DIALOG
      )
      @dialog = dialog
      dialog.set_on_closed { @dialog = nil if @dialog.equal?(dialog) }
      dialog.set_html(page(plan, unit, File.basename(path), zh?))
      dialog.add_action_callback('flow_run') do |_ctx,action,units,encoded,chinese|
        begin
          raise '请先按 Esc 退出预览 / Exit preview with Esc first' if @preview&.active?
          raise 'Invalid action' unless %w[preview attributes colour].include?(action) && UNITS.include?(units)
          raise 'Units mismatch' unless unit=='UNKNOWN' || unit==units
          indexes=JSON.parse(encoded)
          items=checked_items(plan,indexes,::Sketchup.active_model,action)
          if action=='preview'
            @preview=Preview.new(model,items,units)
            model.tools.push_tool(@preview)
          else
            paint=action=='colour'
            msg = if chinese
                    mode=paint ? '修改已核实的顶层叶实例材质并写入属性' : '写入顶层实例的结果属性'
                    "即将#{mode}。共 #{items.size} 条记录，单位 #{units}。请确认当前为模型副本。继续吗？"
                  else
                    mode=paint ? 'Colour verified top-level leaves and write attributes' : 'Write result attributes to outer instances'
                    "#{mode} for #{items.size} records (#{units})? Confirm that this is a model copy."
                  end
            if ::UI.messagebox(msg,MB_YESNO)==IDYES
              count=apply(plan,indexes,units,paint,::Sketchup.active_model)
              dialog.close
              ::UI.messagebox(chinese ? "已更新 #{count} 条记录。Ctrl+Z 撤销。未保存模型。" :
                "Updated #{count} records. Undo with Ctrl+Z. Model not saved.")
            end
          end
        rescue StandardError => error
          ::UI.messagebox(error.message)
        ensure
          dialog.execute_script('window.flowReady()') if dialog.visible?
        end
      end
      dialog.show
    rescue StandardError => error
      ::UI.messagebox(error.message)
    end

    # Percentage edits belong to selected outer occurrences. A shared
    # definition (even a group definition) must remain read-only.
    def percent_value(raw)
      return nil if raw.nil?
      return nil if raw.is_a?(String) && raw.strip.empty?
      text = raw.to_s.strip
      if raw.is_a?(Numeric)
        number = raw.to_f
      elsif text.match?(/\A(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)\s*[%％]?\z/)
        number = Float(text.sub(/\s*[%％]\z/, '').sub(/\.\z/, ''), exception: false)
      end
      unless number && number.finite? && number.between?(0, 100)
        raise tr('请输入 0 至 100 的百分数，小数用点。留空表示清除。', 'Enter a percentage from 0 to 100 with a decimal point. Leave blank to clear.')
      end
      number
    end

    def percent_plan(model)
      raise tr('请退出组或组件编辑模式。', 'Exit group or component editing first.') if model.active_path
      picked = model.selection.to_a
      unless !picked.empty? && picked.all? { |obj| instance?(obj) && obj.valid? }
        raise tr('请只选择顶层的组或组件实例。', 'Select only top-level groups or component instances.')
      end
      ids = picked.map { |obj| pid(obj) }
      roots = {}
      model.entities.each do |obj|
        roots[pid(obj)] = obj if instance?(obj) && obj.valid? && picked.include?(obj)
      end
      unless ids.uniq.length == ids.length && ids.sort == roots.keys.sort
        raise tr('仅能修改当前模型的顶层实例。', 'Only outer instances in the current model can be changed.')
      end
      roots.each_value do |obj|
        if !visible?(obj) || obj.locked? || obj.get_attribute(DICT, 'role') == 'analysis_overlay'
          raise tr('请移除锁定、隐藏或分析覆盖层对象。', 'Deselect locked, hidden or analysis overlay objects.') + " • #{instance_label(obj)} ##{pid(obj)}"
        end
      end
      # Ignore the old root value during inspection so an invalid legacy
      # percentage can be corrected or cleared. Child overrides still apply.
      ctx = capture(model, true, true)
      records = ctx[:objects].values.group_by { |record| pid(record[:bound]) }
      entries = roots.sort.map do |id, obj|
        name = instance_label(obj)
        paths = records.fetch(id, [])
        raise tr('未找到可导出的可见投影面。', 'No visible surface with a horizontal projection.') + " • #{name} ##{id}" if paths.empty?
        masked, inheriting = paths.partition { |record| !record[:zone]['imperv'].nil? }
        if inheriting.any? { |r| r[:locked] }
          raise tr('有锁定的子组将继承数值，请先检查锁定状态。', 'A locked child would inherit this value. Check the lock state.') + " • #{name} ##{id}"
        end
        old = obj.get_attribute(DICT, 'imperv')
        stamp = [id, old.class.name, old.to_s, paths.map { |r| [r[:key], r[:stamp], r[:state]] }]
        { id: id, target: obj, name: name, old: old, count: inheriting.size, masked: masked.size, stamp: stamp }
      end
      { model: model, entries: entries, count: entries.sum { |e| e[:count] },
        masked: entries.sum { |e| e[:masked] },
        stamp: [ctx[:project].values_at('id', 'revision'), entries.map { |e| e[:stamp] }] }
    end

    def percent_changes(plan, value)
      plan[:entries].reject do |e|
        value.nil? ? e[:old].nil? : (e[:old].is_a?(Numeric) && e[:old] == value)
      end
    end

    def set_percent(model, plan, raw)
      value = percent_value(raw)
      unless plan[:model].equal?(model) && ::Sketchup.active_model.equal?(model)
        raise tr('活动模型已更换，请重新选择。', 'The active model changed. Select again.')
      end
      current = percent_plan(model)
      if current[:stamp] != plan[:stamp]
        raise tr('选择、几何或原参数已变化，请重新预览。', 'Selection, geometry or values changed. Review again.')
      end
      edits = percent_changes(current, value)
      return 0 if edits.empty?
      if !value.nil? && edits.all? { |e| e[:count].zero? }
        raise tr('所有子分区都有独立数值，父实例设置无法覆盖。', 'All child surfaces have explicit values. Parent settings cannot override them.')
      end
      label = tr('Flowline · 修改不透水率', 'Flowline · Update imperviousness')
      raise tr('无法开始撤销事务。', 'Could not start an undo operation.') unless model.start_operation(label, true)
      begin
        edits.each do |entry|
          target = entry[:target]
          if value.nil?
            target.delete_attribute(DICT, 'imperv')
          else
            target.set_attribute(DICT, 'imperv', value)
          end
          unless target.get_attribute(DICT, 'imperv') == value
            raise tr('写入失败，已撤销整批修改。', 'Write failed. The batch was rolled back.')
          end
        end
        raise tr('无法提交更改。', 'Unable to commit changes.') unless model.commit_operation
      rescue StandardError
        model.abort_operation
        raise
      end
      edits.length
    end

    def percent_dialog(clear = false)
      model = ::Sketchup.active_model
      return unless model
      plan = percent_plan(model)
      unless clear
        previous = plan[:entries].map { |entry| entry[:old] }.uniq
        initial = previous.size == 1 && previous.first.is_a?(Numeric) ? previous.first.to_s : ''
        prompt = tr('不透水率 %（0–100，留空清除）', 'Imperviousness % (0–100, blank clears)')
        n = plan[:entries].size
        reply = ::UI.inputbox([prompt], [initial], tr("Flowline · #{n} 个顶层实例", "Flowline · #{n} outer instances"))
        return unless reply
        value = percent_value(reply.first)
      end
      edits = percent_changes(plan, value)
      if edits.empty?
        ::UI.messagebox(tr('所选实例无需修改。', 'No changes to selected instances.'))
        return
      end
      count = edits.length
      inherited = edits.sum { |e| e[:count] }
      masked = edits.sum { |e| e[:masked] }
      heading = value.nil? ? tr('清除不透水率', 'Clear imperviousness') : tr("设为 #{value}%", "Set to #{value}%")
      list = edits.first(7).map do |entry|
        old = entry[:old].nil? ? tr('空', 'unset') : "#{utf(entry[:old])[0,18]}%"
        "#{utf(entry[:name])[0,42]} ##{entry[:id]}   ·   #{old}"
      end
      list << tr("另有 #{count-7} 个实例", "Plus #{count-7} instances") if count > 7
      note = tr("仅修改所选 #{count} 个顶层实例，支持一次撤销。共享组件定义不变。\n有 #{inherited} 个可见分区沿用父值，#{masked} 个子分区保留独立值。\n留空导出 null。同步时保留原工程值。0 表示完全透水。",
                "Change #{count} selected outer instances in one undo step. Shared definitions stay unchanged.\n#{inherited} visible zones inherit. #{masked} child zones keep their own values.\nBlank exports null and keeps project values on sync. 0 means fully pervious.")
      message = [heading, list.join("\n"), note, tr('确认应用？', 'Apply these changes?')].join("\n\n")
      return unless ::UI.messagebox(message, MB_YESNO) == IDYES
      changed = set_percent(model, plan, value)
      ::UI.messagebox(tr("已修改 #{changed} 个实例。请另导出场地 JSON，按 1 倍导入 Flowline，预览同步已有分区并重新模拟。坐标已从英寸换算为米，与界面显示单位无关。",
                         "Updated #{changed} instances. Export a new site JSON. Import in Flowline at scale 1, review existing zones, sync and rerun. Inch coordinates are converted to metres regardless of display units."))
    rescue StandardError => err
      ::UI.messagebox(err.message)
    end

    # Read-only comparison lookup. The only mutation permitted here is selection.
    class ChangeRecord < Hash
      def []=(key, value)
        raise '重复 JSON 键 / Duplicate JSON key' if key?(key)
        super
      end
    end

    def change_guard(ok, message = '对照文件不完整或已修改 / Invalid or changed comparison')
      raise message unless ok
    end

    def change_file(path, expected = nil, limit = 8 * 1024 * 1024)
      change_guard(File.file?(path) && File.size(path) <= limit,
                   '请保留同一版本的完整对照文件和交接包 / Keep the original comparison and Design files together')
      raw = File.binread(path, limit + 1)
      change_guard(raw && raw.bytesize <= limit)
      change_guard(!expected || digest(raw, 64) == expected, '文件摘要不符 / File digest mismatch')
      raw.force_encoding(Encoding::UTF_8)
      change_guard(raw.valid_encoding?)
      raw.sub(/\A\uFEFF/, '')
    end

    def change_json(raw)
      doc = JSON.parse(raw, object_class: ChangeRecord, max_nesting: 48)
      change_guard(doc.is_a?(Hash))
      doc
    end

    def change_close(a,b)
      a.is_a?(Numeric) && b.is_a?(Numeric) && a.finite? && b.finite? &&
        (a-b).abs <= [1e-8, 1e-11 * [a.abs,b.abs].max].max
    end

    def change_cell(text)
      text.match?(/\A[=+@-]/) ? "'#{text}" : text
    end

    def read_changes(csv_path)
      note = change_json(change_file(File.join(File.dirname(csv_path), 'Comparison.json'),nil,24*1024*1024))
      change_guard(note['schema']=='Flowline.comparison/1' && note['packages'].is_a?(Array) &&
                   note['packages'].size==2 && note['packages'].uniq.size==2 &&
                   note['packages'].all? { |s| s.is_a?(String) && s.match?(/\A[0-9a-f]{64}\z/) })
      expected = note.fetch('files').fetch('Changes.csv')
      change_guard(expected.is_a?(String) && expected.size==64)
      table = CSV.parse(change_file(csv_path,expected))
      meta = note.fetch('metadata')
      unit = meta['flow']
      change_guard(UNITS.drop(1).include?(unit) && note['inputs']==meta['inputs'] &&
                   note['inputs'].is_a?(Array) && note['inputs'].size==2 &&
                   note['inputs'].all? { |s| s.is_a?(String) && s.match?(/\A[0-9a-f]{10}\z/) })
      fields = %w[catchment source_object mesh_m2 model_m2 nonlid_m2 imperv_A_pct imperv_B_pct B_minus_A_pp net_removed_m2]
      fields += %w[local_peak_A local_peak_B B_minus_A].map { |field| "#{field}_#{unit}" }
      change_guard(table.shift==fields && table.length.between?(1,120) &&
                   meta['rows'].is_a?(Array) && meta['rows'].size==table.length)
      index = {}
      names = {}
      meta['rows'].each do |item|
        key, name = item.values_at('id','model')
        change_guard([key,name].all? { |s| s.is_a?(String) && !s.empty? && s==utf(s) && s.length<=4096 })
        change_guard(!index.key?(key.downcase) && !names.key?(name.downcase), '重复编号或对象 / Duplicate ID or source')
        index[key.downcase] = item
        names[name.downcase] = true
      end
      encoded = {}
      index.each_value do |row|
        key = change_cell(row['id'])
        change_guard(!encoded.key?(key))
        encoded[key]=row
      end
      rows = table.map do |cells|
        item = encoded.delete(cells[0])
        change_guard(cells.size==12 && item && cells[1]==change_cell(item['model']),
                     '编号重复或对象不符 / Duplicate ID or wrong source object')
        values = cells.drop(2).map do |s|
          change_guard(s.is_a?(String) && s.size<=64 && s.match?(/\A[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?\z/))
          val = Float(s,exception:false)
          change_guard(val && val.finite?)
          val
        end
        mesh, model, effective, a,b,pp,removed,qa,qb,dq = values
        change_guard(mesh>0 && model>0 && (model-mesh).abs<=[0.01,model*0.02].max &&
                     effective.between?(0,model) && a.between?(0,100) && b.between?(0,100) &&
                     qa>=0 && qb>=0 && pp==b-a && dq==qb-qa &&
                     change_close(removed,(a-b)*effective/100.0), '变化量或数值无效 / Invalid changes or values')
        change_guard(item.values_at('area','model_m2','nonlid_m2','a','b','removed','qa','qb') ==
                     [mesh,model,effective,a,b,removed,qa,qb])
        name=item['model']
        tag=MARKER.match(name)
        change_guard(tag || !name.include?('~SU3'))
        {id:item['id'],name:name,display:tag ? tag.pre_match : name,token:tag&.captures,
         area:mesh,a:a,b:b,removed:removed}
      end
      change_guard(encoded.empty? && rows.map { |r| !!r[:token] }.uniq.size==1 &&
                   change_close(rows.sum { |r| r[:removed] },meta['removed']))
      [note,rows]
    end

    # Compare all triangles at micrometre resolution, retaining winding.
    def change_mesh(zone)
      vertices = zone.fetch('vertices').map do |pt|
        change_guard(pt.is_a?(Array) && pt.size==3 && pt.all? { |n| n.is_a?(Numeric) && n.finite? && n.abs <= 1e12 })
        pt.map { |n| (n*1_000_000).round }
      end
      faces=zone.fetch('faces')
      change_guard(faces.length.between?(1,MAX_FACES))
      faces.map do |face|
        change_guard(face.is_a?(Array) && face.size==3 && face.uniq.size==3 &&
                     face.all? { |v| v.is_a?(Integer) && v.between?(0,vertices.size-1) })
        tri = face.map { |v| vertices.fetch(v) }
        tri.rotate(tri.index(tri.min))
      end.sort
    end

    def change_native(model,note,rows,link)
      msg='模型与所选交接包不符 / Model or Design package mismatch'
      change_guard(link && File.file?(link) && File.size(link).between?(1,16*1024*1024) &&
                   !model.path.to_s.empty? && File.file?(model.path),msg)
      raw=File.binread(link,16*1024*1024+1)
      side=note['packages'].index(digest(raw,64))
      change_guard(side && raw.size<=16*1024*1024,msg)
      doc=change_json(raw.force_encoding(Encoding::UTF_8).sub(/\A\uFEFF/,''))
      change_guard(doc['inp']==note['inputs'][side] && doc['flow']==note['metadata']['flow'] &&
                   doc['scale']==1 && doc['units']=='m' && doc['ids'].sort==rows.map { |r| r[:id] }.sort,msg)
      hash=::Digest::SHA256.file(model.path).hexdigest
      originals=doc['file'].to_s.downcase.end_with?('.skp') && hash==doc['sha256']
      copy=%w[Analysis.skp Overlay.skp].find { |key| doc['files'][key]==hash }
      if copy && note.key?('models')
        change_guard(note['models'].is_a?(Array) && note['models'].size==2 &&
                     note['models'][side].is_a?(Hash) && note['models'][side][copy]==hash,msg)
      end
      change_guard(originals || copy,msg)
      change_guard(!model.respond_to?(:modified?) || !model.modified?,
                   '原生模型已有未保存编辑，请重新打开对应文件 / Reopen the saved matching model')
      path=File.join(File.dirname(link),'Surfaces.json')
      expected=doc.fetch('files').fetch('Surfaces.json')
      change_guard(expected.is_a?(String) && expected.size==64,msg)
      site=change_json(change_file(path,expected,32*1024*1024))
      change_guard(site['format']=='SWMM-Site/1' && site['units']=='m',msg)
      zones=site.fetch('zones').group_by { |z| z.fetch('name') }
      preview=doc.fetch('parameters').fetch('preview').group_by { |z| z.fetch('id') }
      change_guard(zones.size==rows.size && preview.size==rows.size,msg)
      rows.each do |r|
        key=r[:name]
        change_guard(zones[key]&.size==1 && preview[r[:id]]&.size==1,msg)
        param=preview[r[:id]].first
        change_guard(param['name']==key && param['source_count']==1 &&
                     change_close(param['model'],side.zero? ? r[:a] : r[:b]),msg)
        r[:surface]=zones[key].first
      end
    end

    def changes_plan(model,path,link=nil,all_zones=false)
      note,rows=read_changes(path)
      change_native(model,note,rows,link) unless rows.first[:token]
      ctx=capture(model)
      named=ctx[:objects].values.group_by { |obj| obj[:label] }
      seen={}
      targets=[]
      stamps=[]
      rows.each do |r|
        status,obj=match(r,ctx,named)
        change_guard(obj && obj[:path].length==1 && !obj[:locked] && !obj[:has_children] && !seen[obj[:key]],
                     "对象缺失、重复、锁定或非顶层 / Unavailable or ambiguous top-level source · #{r[:id]} (#{status})")
        seen[obj[:key]]=true
        zone=obj[:zone]
        if r[:surface]
          change_guard(change_mesh(r[:surface])==change_mesh(zone),
                       "原场地三角网已变化 / Source mesh changed · #{r[:id]}")
        end
        sk=zone.fetch('sketchup')
        up,down=sk.values_at('projectedUpM2','projectedDownM2')
        change_guard([up+down,up].any? { |area| change_close(area,r[:area]) },
                     "场地面积不符 / Area mismatch · #{r[:id]}")
        stamps << [r[:id],r[:name],r[:a],r[:b],obj[:key],obj[:stamp],obj[:state]]
        targets << [obj[:bound],r] if all_zones || r[:a]!=r[:b]
      end
      change_guard(!targets.empty?,'没有改变不透水率的分区 / No imperviousness changes')
      result={targets:targets,stamp:[ctx[:project],note['packages'],note['files']['Changes.csv'],stamps]}
      result[:note]=note if all_zones
      result
    end

    def changes_dialog
      model=::Sketchup.active_model
      path=::UI.openpanel(tr('选择对照结果 Changes.csv','Choose comparison Changes.csv'),nil,'CSV (*.csv)|*.csv||')
      return unless path
      _,rows=read_changes(path)
      unless rows.first[:token]
        link=::UI.openpanel(tr('选择当前模型对应的 Design/Link.json','Choose Design/Link.json for this model'),nil,'JSON (*.json)|*.json||')
        return unless link
      end
      change_guard(::Sketchup.active_model.equal?(model),'活动模型已改变 / Active model changed')
      before=changes_plan(model,path,link)
      previous=model.selection.to_a
      count=before[:targets].size
      list=before[:targets].first(10).map { |_,r| "#{r[:id]} · #{r[:display][0,44]}    #{r[:a]}% → #{r[:b]}%" }
      note=tr("用 #{count} 个不透水率变化的顶层实例替换当前选择？只改变选择集。",
              "Replace the current selection with #{count} outer instances whose imperviousness changed? Selection only.")
      return unless ::UI.messagebox(([note]+list).join("\n"),MB_YESNO)==IDYES
      now=changes_plan(model,path,link)
      change_guard(model.equal?(::Sketchup.active_model) && now[:stamp]==before[:stamp] &&
                   previous.size==model.selection.to_a.size && (previous-model.selection.to_a).empty?,
                   '模型或文件已改变，请重新核查 / Model or comparison changed. Reopen the files.')
      chosen=now[:targets].map(&:first)
      selection=model.selection
      prior=selection.to_a
      begin
        selection.clear
        selection.add(chosen)
        change_guard(selection.to_a.size==chosen.size && (selection.to_a-chosen).empty?,
                     '未能完整选择 / Incomplete selection')
      rescue StandardError
        selection.clear
        selection.add(prior) unless prior.empty?
        raise
      end
    rescue StandardError => err
      ::UI.messagebox(err.message)
    end


    # Model time is a calendar clock. UTC arithmetic prevents host DST changes.
    # Never reinterpret a model date as a real-world timezone or a wall clock.
    def trace_clock(text)
      change_guard(text.is_a?(String) && text.match?(/\A\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\z/),
                   '报告时刻格式无效 / Invalid model timestamp')
      fields=text.scan(/\d+/).map(&:to_i)
      stamp=Time.utc(*fields)
      change_guard(fields.first>0 && stamp.strftime('%Y-%m-%dT%H:%M:%S')==text,
                   '报告时刻无效 / Invalid model timestamp')
      stamp
    end

    def trace_pair(curves,n)
      valid=curves.is_a?(Array) && curves.size==2 && curves.all? do |s|
        s.is_a?(Array) && s.length==n && s.all? { |v| v.is_a?(Numeric) && v.finite? && v>=0 && v<=3.403e38 }
      end
      change_guard(valid,'径流记录缺失或数值无效 / Incomplete or invalid runoff samples')
    end

    def trace_data(note)
      meta=note.fetch('metadata')
      data=meta['series']
      change_guard(data.is_a?(Hash),'此对照不含完整径流时序，请使用新版重新导出两版。 / Re-export both designs with complete runoff series.')
      rows=meta.fetch('rows')
      n,step,first,zones,system=data.values_at('n','step','start','zones','system')
      change_guard(n.is_a?(Integer) && n.between?(1,20_000) && (rows.size+1)*n<=250_000 &&
                   step.is_a?(Integer) && step.between?(1,2_147_483_647),
                   '报告步数或间隔无效 / Invalid interval or report count')
      start=trace_clock(first)
      change_guard((start+(n-1)*step).year<=9999,'报告结束时刻无效 / Invalid final report time')
      change_guard(zones.is_a?(Hash) && zones.keys.sort==rows.map { |r| r.fetch('id') }.sort,
                   '时序与分区不一致 / Catchments and series disagree')
      trace_pair(system,n)
      rows.each do |r|
        pair=zones.fetch(r['id'])
        trace_pair(pair,n)
        change_guard(pair.map(&:max)==r.values_at('qa','qb'),
                     "时序与局部峰值不符 / Local peak mismatch · #{r['id']}")
      end
      mark=meta['bookmark']
      if meta.key?('bookmark')
        change_guard(mark.is_a?(Hash) && zones.key?(mark['id']) &&
                     mark['report'].is_a?(Integer) && mark['report'].between?(1,n) &&
                     mark['mode'].is_a?(Integer) && mark['mode'].between?(0,2),
                     '出图书签的分区、报告编号或模式无效 / Invalid export bookmark: catchment, report or mode')
      end
      {n:n,step:step,start:start,unit:meta['flow'],zones:zones,system:system,bookmark:mark}
    end

    # Where the companion table is present, also verify its hash and independent
    # time / variable / ID records. Changes.csv remains the only file picker.
    def trace_companion(path,note,info)
      csv=File.join(File.dirname(path),'Hydrographs.csv')
      hash=note['files']['Hydrographs.csv']
      return nil unless hash && File.exist?(csv)
      change_guard(hash.is_a?(String) && hash.match?(/\A[0-9a-f]{64}\z/))
      table=CSV.new(change_file(csv,hash,32*1024*1024))
      header=%w[report model_time type id]+%w[A B B_minus_A].map { |s| "#{s}_#{info[:unit]}" }
      error='时序表与报告时间或流量不符 / Hydrograph times or values disagree'
      change_guard(table.shift==header,error)
      columns=[['system','System',info[:system]]]
      note['metadata']['rows'].each do |r|
        columns<<['subcatchment',change_cell(r['id']),info[:zones][r['id']]]
      end
      info[:n].times do |i|
        stamp=(info[:start]+i*info[:step]).strftime('%Y-%m-%dT%H:%M:%S')
        columns.each do |kind,name,series|
          row=table.shift
          change_guard(row && row.size==7 && row.first(4)==[(i+1).to_s,stamp,kind,name],error)
          a,b=series[0][i],series[1][i]
          vals=row.last(3).map { |v| v && v.size<=64 ? Float(v,exception:false) : nil }
          change_guard(vals==[a,b,b-a],error)
        end
      end
      change_guard(table.shift.nil?,error)
      hash
    end

    def trace_plan(model,path,link=nil)
      plan=changes_plan(model,path,link,true)
      note=plan.delete(:note)
      info=trace_data(note)
      companion=trace_companion(path,note,info)
      plan[:stamp]<<digest(JSON.generate(note),64)<<companion
      info[:companion]=!!companion
      plan[:info]=info
      plan
    end

    def trace_read(info,id,kind,number)
      zone=info[:zones].fetch(id)
      curves=case kind
             when :system_a then info[:system][0]
             when :system_b then info[:system][1]
             when :local_a then zone[0]
             when :local_b then zone[1]
             when :report then nil
             else raise '选择无效 / Invalid jump'
             end
      if curves
        i=curves.index(curves.max)
      else
        text=number.to_s.strip
        change_guard(text.match?(/\A[1-9]\d{0,4}\z/) && text.to_i<=info[:n],
                     "报告编号须在 1 至 #{info[:n]} / Use report 1 to #{info[:n]}")
        i=text.to_i-1
      end
      sample=lambda do |s|
        a,b=s[0][i],s[1][i]
        [a,b,b-a]
      end
      {report:i+1, time:(info[:start]+i*info[:step]).strftime('%Y-%m-%d %H:%M:%S'),
       zone:sample.call(zone),system:sample.call(info[:system]),zero:curves && curves.max.zero?}
    end

    def trace_select(model,target,prior)
      selection=model.selection
      begin
        selection.clear
        selection.add([target])
        change_guard(selection.to_a==[target],'未能选择对应对象 / Selection failed')
        model.active_view.zoom(selection)
      rescue StandardError
        selection.clear
        selection.add(prior) unless prior.empty?
        raise
      end
    end

    def trace_dialog
      model=::Sketchup.active_model
      previous=model.selection.to_a
      path=::UI.openpanel(tr('选择对照结果 Changes.csv','Choose comparison Changes.csv'),nil,'CSV (*.csv)|*.csv||')
      return unless path
      note,rows=read_changes(path)
      trace_data(note)
      unless rows.first[:token]
        link=::UI.openpanel(tr('选择当前模型对应的 Design/Link.json','Choose Design/Link.json for this model'),nil,'JSON (*.json)|*.json||')
        return unless link
      end
      same=lambda do
        model.equal?(::Sketchup.active_model) && previous.size==model.selection.to_a.size &&
          (previous-model.selection.to_a).empty?
      end
      changed='活动模型、选择或结果已改变，请重新核对。 / Active model, selection or results changed. Reopen the files.'
      change_guard(same.call,changed)
      before=trace_plan(model,path,link)
      info=before[:info]
      choices=before[:targets].select { |obj,_| previous.empty? || previous.include?(obj) }
      change_guard(!choices.empty? && (previous.empty? || choices.size==previous.size),
                   '只选已核对的顶层分区，或清空选择以浏览全部分区。 / Select verified top-level catchments only, or deselect to browse all.')
      labels=choices.map.with_index { |(_,r),i| "#{i+1}. #{r[:id][0,48]} · #{r[:display][0,32]}".tr('|','｜') }
      jumps=tr(['系统 A 峰值','系统 B 峰值','本区 A 峰值','本区 B 峰值','指定报告编号'],
               ['System A peak','System B peak','Local A peak','Local B peak','Report number'])
      question=tr(['汇水区','跳转到',"指定编号 (1–#{info[:n]})"],
                  ['Catchment','Jump to',"Report number (1–#{info[:n]})"])
      defaults=[labels.first,jumps.first,'1']
      title=tr('按报告时刻核对径流','Compare runoff by report time')
      mark=info[:bookmark]
      if mark
        pos=choices.index { |_,r| r[:id]==mark['id'] }
        if pos
          defaults=[labels[pos],jumps.last,mark['report'].to_s]
          source=tr('出图书签','Export bookmark')+" · #{mark['id']} ##{mark['report']} · #{%w[A B B−A][mark['mode']]}"
          title+=" · #{source}"
        else
          title+=tr(' · 出图书签不在所选区，未套用',' · Export bookmark outside selection, not applied')
        end
      end
      answer=::UI.inputbox(question,defaults,[labels.join('|'),jumps.join('|'),''],title)
      return unless answer
      index=labels.index(answer[0])
      jump=jumps.index(answer[1])
      change_guard(index && jump)
      target,r=choices[index]
      id=r[:id]
      value=trace_read(info,id,%i[system_a system_b local_a local_b report][jump],answer[2])
      line=lambda { |values| format('A %.7g     B %.7g     B−A %+.7g',*values) }
      ui=["#{id} · #{r[:display][0,64]}",
          tr("报告 #{value[:report]} / #{info[:n]}   ·   模型时间","Report #{value[:report]} / #{info[:n]}   ·   Model time"),
          "#{value[:time]}    Δt #{info[:step]} s",jumps[jump],
          tr("本区径流 · #{info[:unit]}","Local runoff · #{info[:unit]}"),line.call(value[:zone]),
          tr("系统径流 · #{info[:unit]}","System runoff · #{info[:unit]}"),line.call(value[:system])]
      ui<<source if source && jump==4 && id==mark['id'] && value[:report]==mark['report']
      ui<<tr('该序列全为零，定位第一条。','This series is all zero. Showing the first sample.') if value[:zero]
      ui<<tr('并列峰值取首次报告时刻。','Ties use the earliest report time.') if jump<4 && !value[:zero]
      ui<<tr('未附独立过程表，仅核对内嵌时序。','No companion table. Embedded series only.') unless info[:companion]
      ui<<tr('替换当前选择并缩放到该分区？','Replace selection and zoom to this catchment?')
      return unless ::UI.messagebox(ui.join("\n"),MB_YESNO)==IDYES
      change_guard(same.call,changed)
      now=trace_plan(model,path,link)
      current=now[:targets].find { |_,t| t[:id]==id }
      change_guard(same.call && before[:stamp]==now[:stamp] && current && current.first==target,changed)
      trace_select(model,target,previous)
    rescue StandardError => err
      ::UI.messagebox(err.message)
    end

    def install_menu
      return if @registered
      menu = ::UI.menu('Extensions').add_submenu(TITLE)
      menu.add_item(tr('批量设置不透水率…','Set imperviousness for selection…')) { percent_dialog(false) }
      menu.add_item(tr('清除选中实例不透水率…','Clear imperviousness for selection…')) { percent_dialog(true) }
      menu.add_item(tr('导出可见场地 JSON…','Export visible site JSON…')) { export_dialog(false) }
      menu.add_item(tr('导出选中组和组件…','Export selected instances…')) { export_dialog(true) }
      menu.add_item(tr('回传 SWMM 峰值…','Return SWMM peaks…')) { open_dialog }
      menu.add_item(tr('选择不透水率变化的组和组件…','Select groups and components with changed imperviousness…')) { changes_dialog }
      menu.add_item(tr('按报告时刻核对分区与系统径流…','Compare local and system runoff by report time…')) { trace_dialog }
      @registered = true
    end
  end
end

if defined?(::Sketchup) && defined?(::UI::HtmlDialog)
  FlowlineSWMM::ResultsBridge.install_menu
end

