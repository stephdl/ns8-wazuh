<!--
  Copyright (C) 2022 Nethesis S.r.l.
  SPDX-License-Identifier: GPL-3.0-or-later
-->
<template>
  <cv-grid fullWidth>
    <cv-row>
      <cv-column class="page-title">
        <h2>{{ $t("settings.title") }}</h2>
      </cv-column>
    </cv-row>
    <cv-row v-if="error.getConfiguration">
      <cv-column>
        <NsInlineNotification
          kind="error"
          :title="$t('action.get-configuration')"
          :description="error.getConfiguration"
          :showCloseButton="false"
        />
      </cv-column>
    </cv-row>
    <cv-row v-if="error.getStatus">
      <cv-column>
        <NsInlineNotification
          kind="error"
          :title="$t('action.get-status')"
          :description="error.getStatus"
          :showCloseButton="false"
        />
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <!-- novalidate: the browser check would stop Save before the bar shows the refused fields -->
        <cv-form
          novalidate
          @submit.prevent="configureModule"
          @mousedown.capture="markPointerPress"
          @focusin="keepFocusClear"
          :class="[
            'settings-form',
            {
              'save-failed':
                error.configureModule || error.listUserDomains || isSaveRefused,
            },
          ]"
        >
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.web_access") }}</h3>
              <p>{{ $t("settings.web_access_description") }}</p>
            </div>
            <div class="section-body">
              <NsInlineNotification
                v-if="isConfigLoaded && !isConfigured"
                kind="info"
                :title="$t('settings.host_choose_title')"
                :description="$t('settings.host_choose_description')"
                :showCloseButton="false"
                class="maxwidth"
              />
              <cv-text-input
                :label="$t('settings.wazuh_fqdn')"
                placeholder="wazuh.example.org"
                v-model.trim="host"
                class="mg-bottom maxwidth"
                :helper-text="hostHelperText"
                :invalid-message="$t(error.host)"
                :disabled="
                  loading.getConfiguration ||
                  loading.configureModule ||
                  isHostLocked
                "
                ref="host"
              >
              </cv-text-input>
              <NsToggle
                value="letsEncrypt"
                :label="core.$t('apps_lets_encrypt.request_https_certificate')"
                v-model="isLetsEncryptEnabled"
                :disabled="stillLoading"
                class="mg-bottom"
              >
                <template #tooltip>
                  <div class="mg-bottom-sm">
                    {{ core.$t("apps_lets_encrypt.lets_encrypt_tips") }}
                  </div>
                  <div class="mg-bottom-sm">
                    <cv-link @click="goToCertificates">
                      {{ core.$t("apps_lets_encrypt.go_to_tls_certificates") }}
                    </cv-link>
                  </div>
                </template>
                <template slot="text-left">{{
                  $t("settings.disabled")
                }}</template>
                <template slot="text-right">{{
                  $t("settings.enabled")
                }}</template>
              </NsToggle>
              <NsInlineNotification
                v-if="isLetsEncryptCurrentlyEnabled && !isLetsEncryptEnabled"
                kind="warning"
                :title="
                  core.$t('apps_lets_encrypt.lets_encrypt_disabled_warning')
                "
                :description="
                  core.$t(
                    'apps_lets_encrypt.lets_encrypt_disabled_warning_description',
                    {
                      node: status.node_ui_name || status.node,
                    }
                  )
                "
                :showCloseButton="false"
              />
              <div v-if="validationErrorDetails.length" ref="certificateError">
                <NsInlineNotification
                  kind="error"
                  :title="
                    core.$t('apps_lets_encrypt.cannot_obtain_certificate')
                  "
                  :showCloseButton="false"
                >
                  <template #description>
                    <div class="flex flex-col gap-2">
                      <div
                        v-for="(detail, index) in validationErrorDetails"
                        :key="index"
                      >
                        {{ detail }}
                      </div>
                    </div>
                  </template>
                </NsInlineNotification>
              </div>
            </div>
          </cv-tile>
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.admin_account") }}</h3>
              <p>{{ $t("settings.admin_account_description") }}</p>
            </div>
            <div class="section-body">
              <NsToggle
                v-if="isConfigured"
                key="changeAdminPassword"
                value="changeAdminPassword"
                :label="$t('settings.change_admin_password')"
                v-model="isChangePassword"
                :disabled="stillLoading"
                class="mg-bottom"
              >
                <template slot="text-left">{{
                  $t("settings.disabled")
                }}</template>
                <template slot="text-right">{{
                  $t("settings.enabled")
                }}</template>
              </NsToggle>
              <NsPasswordInput
                v-if="isPasswordActive"
                key="adminPassword"
                :newPasswordLabel="$t('settings.admin_password')"
                :confirmPasswordLabel="$t('settings.admin_password_confirm')"
                v-model="adminPassword"
                @passwordValidation="onAdminPasswordValidation"
                :newPasswordInvalidMessage="$t(error.admin_password)"
                :confirmPasswordInvalidMessage="
                  $t(error.admin_password_confirm)
                "
                :passwordHideLabel="core.$t('password.hide_password')"
                :passwordShowLabel="core.$t('password.show_password')"
                :lengthLabel="core.$t('password.long_enough')"
                :lowercaseLabel="core.$t('password.lowercase_letter')"
                :uppercaseLabel="core.$t('password.uppercase_letter')"
                :numberLabel="core.$t('password.number')"
                :symbolLabel="core.$t('password.symbol')"
                :equalLabel="core.$t('password.equal')"
                :focus="focusPasswordField"
                :minLength="12"
                :disabled="stillLoading"
                class="mg-bottom maxwidth"
              />
            </div>
          </cv-tile>
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.authentication") }}</h3>
              <p>{{ $t("settings.authentication_description") }}</p>
            </div>
            <div class="section-body">
              <NsComboBox
                v-model="ldapDomain"
                :options="domains"
                auto-highlight
                :title="$t('settings.ldap_domain')"
                :label="$t('settings.choose_ldap_domain')"
                :invalid-message="$t(error.ldap_domain)"
                :disabled="stillLoading || loading.listUserDomains"
                tooltipAlignment="start"
                tooltipDirection="top"
                class="mg-bottom maxwidth"
                ref="ldap_domain"
              >
                <template slot="tooltip">{{
                  $t("settings.ldap_domain_tooltip")
                }}</template>
              </NsComboBox>
              <cv-text-input
                v-if="ldapDomain && ldapDomain !== '-'"
                :label="$t('settings.ldap_admin_group')"
                placeholder="wazuh-admins"
                v-model.trim="ldapAdminGroup"
                class="mg-bottom maxwidth"
                :invalid-message="$t(error.ldap_admin_group)"
                :disabled="stillLoading"
                ref="ldap_admin_group"
              >
              </cv-text-input>
              <cv-text-input
                v-if="ldapDomain && ldapDomain !== '-'"
                :label="$t('settings.ldap_readonly_group')"
                :helper-text="$t('settings.ldap_readonly_group_helper')"
                placeholder="wazuh-readers"
                v-model.trim="ldapReadonlyGroup"
                class="mg-bottom maxwidth"
                :invalid-message="$t(error.ldap_readonly_group)"
                :disabled="stillLoading"
                ref="ldap_readonly_group"
              >
              </cv-text-input>
            </div>
          </cv-tile>
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.log_storage") }}</h3>
              <p>{{ $t("settings.log_storage_description") }}</p>
            </div>
            <div class="section-body">
              <NsToggle
                value="indexUnclassified"
                :label="$t('settings.index_unclassified_events')"
                v-model="indexUnclassifiedEvents"
                :disabled="stillLoading"
                class="mg-bottom"
              >
                <template #tooltip>{{
                  $t("settings.index_unclassified_events_tooltip")
                }}</template>
                <template slot="text-left">{{
                  $t("settings.disabled")
                }}</template>
                <template slot="text-right">{{
                  $t("settings.enabled")
                }}</template>
              </NsToggle>
              <NsTextInput
                type="number"
                min="30"
                max="3650"
                v-model.number="retentionDays"
                :label="$t('settings.retention_days')"
                :helper-text="$t('settings.retention_days_helper')"
                :invalid-message="$t(error.retention_days)"
                :disabled="stillLoading"
                class="mg-bottom maxwidth"
                ref="retention_days"
              />
            </div>
          </cv-tile>
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.alert_export") }}</h3>
              <p>{{ $t("settings.alert_export_description") }}</p>
            </div>
            <div class="section-body">
              <cv-text-input
                :label="$t('settings.export_url')"
                placeholder="https://logs.example.org/wazuh"
                v-model.trim="exportUrl"
                class="mg-bottom maxwidth"
                :helper-text="$t('settings.export_url_helper')"
                :invalid-message="$t(error.export_url)"
                :disabled="stillLoading"
                ref="export_url"
              >
              </cv-text-input>
              <NsTextInput
                v-if="exportUrl"
                type="password"
                v-model.trim="exportToken"
                :label="$t('settings.export_token')"
                :placeholder="
                  exportTokenSet ? $t('settings.export_token_set') : ''
                "
                :helper-text="$t('settings.export_token_helper')"
                :passwordShowLabel="$t('settings.show')"
                :passwordHideLabel="$t('settings.hide')"
                :invalid-message="$t(error.export_token)"
                :disabled="stillLoading"
                class="mg-bottom maxwidth"
                ref="export_token"
              />
            </div>
          </cv-tile>
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.notifications") }}</h3>
              <p>{{ $t("settings.notifications_description") }}</p>
            </div>
            <div class="section-body">
              <h4 class="mg-bottom">
                {{ $t("settings.notify_title") }}
              </h4>
              <NsInlineNotification
                v-if="!smarthostEnabled"
                kind="warning"
                :title="$t('settings.smarthost_missing_title')"
                :description="$t('settings.smarthost_missing_description')"
                :actionLabel="$t('settings.go_to_smarthost')"
                @action="goToSmarthost"
                :showCloseButton="false"
                class="maxwidth"
              />
              <NsToggle
                value="notifyEnabled"
                :label="$t('settings.notify_enabled')"
                v-model="notifyEnabled"
                :disabled="stillLoading || !smarthostEnabled"
                class="mg-bottom"
              >
                <template slot="text-left">{{
                  $t("settings.disabled")
                }}</template>
                <template slot="text-right">{{
                  $t("settings.enabled")
                }}</template>
              </NsToggle>
              <template v-if="notifyEnabled">
                <cv-text-area
                  v-model.trim="notifyRecipients"
                  :label="$t('settings.notify_recipients')"
                  :helper-text="$t('settings.notify_recipients_helper')"
                  :invalid-message="$t(error.notify_recipients)"
                  :disabled="stillLoading || !smarthostEnabled"
                  placeholder="soc@example.org"
                  class="mg-bottom maxwidth"
                  ref="notify_recipients"
                >
                </cv-text-area>
                <NsTextInput
                  v-model.trim="notifySender"
                  :label="$t('settings.notify_sender')"
                  :placeholder="host ? 'wazuh@' + host : 'wazuh@example.org'"
                  :helper-text="$t('settings.notify_sender_helper')"
                  :invalid-message="$t(error.notify_sender)"
                  :disabled="stillLoading || !smarthostEnabled"
                  class="mg-bottom maxwidth"
                  ref="notify_sender"
                />
              </template>
              <h4 class="mg-bottom">
                {{ $t("settings.telegram_title") }}
              </h4>
              <NsToggle
                value="telegramEnabled"
                :label="$t('settings.telegram_enabled')"
                v-model="telegramEnabled"
                :disabled="stillLoading"
                class="mg-bottom"
              >
                <template slot="text-left">{{
                  $t("settings.disabled")
                }}</template>
                <template slot="text-right">{{
                  $t("settings.enabled")
                }}</template>
              </NsToggle>
              <template v-if="telegramEnabled">
                <div class="token-row">
                  <NsTextInput
                    type="password"
                    v-model.trim="telegramToken"
                    :label="$t('settings.telegram_token')"
                    :placeholder="
                      telegramTokenSet ? $t('settings.telegram_token_set') : ''
                    "
                    :invalid-message="$t(error.telegram_token)"
                    :passwordShowLabel="$t('settings.show')"
                    :passwordHideLabel="$t('settings.hide')"
                    :disabled="stillLoading"
                    class="token-field"
                    ref="telegram_token"
                  />
                  <NsButton
                    type="button"
                    v-if="telegramTokenSet"
                    kind="danger--tertiary"
                    size="field"
                    :disabled="stillLoading || !isDomainListLoaded"
                    @click="isShownRemoveTokenModal = true"
                    class="side-button"
                    >{{ $t("settings.telegram_remove_token") }}</NsButton
                  >
                </div>
                <div class="field-helper mg-bottom">
                  {{ $t("settings.telegram_token_helper") }}
                </div>
                <NsToggle
                  value="telegramAdminEnabled"
                  :label="$t('settings.telegram_admin_enabled')"
                  v-model="telegramAdminEnabled"
                  :disabled="stillLoading || !telegramHasToken"
                  class="mg-bottom"
                >
                  <template slot="text-left">{{
                    $t("settings.disabled")
                  }}</template>
                  <template slot="text-right">{{
                    $t("settings.enabled")
                  }}</template>
                </NsToggle>
                <TelegramChat
                  v-if="telegramAdminEnabled && !stillLoading"
                  :key="telegramChatKey"
                  v-model="telegramChatId"
                  :label="$t('settings.telegram_chat_id')"
                  :helper="$t('settings.telegram_chat_id_helper')"
                  :token="telegramToken"
                  :ready="telegramHasToken"
                  :invalidMessage="$t(error.telegram_chat_id)"
                  ref="telegram_chat_id"
                />
              </template>
              <!-- One level for every channel: the same findings reach the mailbox and the chat -->
              <cv-dropdown
                v-if="notifyEnabled || telegramEnabled"
                v-model="notifyMinLevel"
                :label="$t('settings.notify_min_level')"
                :helper-text="$t('settings.notify_min_level_helper')"
                :disabled="stillLoading"
                class="mg-bottom maxwidth"
              >
                <cv-dropdown-item
                  v-for="level in notifyLevels"
                  :key="level"
                  :value="level"
                  >{{ $t("settings.level_" + level) }}</cv-dropdown-item
                >
              </cv-dropdown>
            </div>
          </cv-tile>
          <!-- Sticky stops at its parent: keep the bar a child of the form -->
          <div ref="saveBar" class="save-bar">
            <p
              v-if="isConfigLoaded && missingFields.length && !stillLoading"
              class="bx--form__helper-text save-helper"
            >
              {{ $t("settings.to_save") }}: {{ missingFields.join(", ") }}
            </p>
            <NsInlineNotification
              v-if="error.listUserDomains"
              kind="error"
              :title="$t('action.list-user-domains')"
              :description="error.listUserDomains"
              :showCloseButton="false"
              class="save-error"
            />
            <NsInlineNotification
              v-if="isSaveRefused"
              kind="error"
              :title="$t('error.validation_error')"
              :description="refusedFields.join(', ')"
              :showCloseButton="false"
              class="save-error"
            />
            <NsInlineNotification
              v-if="error.configureModule"
              kind="error"
              :title="$t('action.configure-module')"
              :description="error.configureModule"
              :showCloseButton="false"
              class="save-error"
            />
            <NsButton
              kind="primary"
              :icon="Save20"
              :loading="loading.configureModule"
              :disabled="isSaveDisabled"
              >{{ $t("settings.save") }}</NsButton
            >
          </div>
        </cv-form>
      </cv-column>
    </cv-row>
    <NsModal
      size="default"
      kind="danger"
      :visible="isShownRemoveTokenModal"
      :primary-button-disabled="loading.configureModule"
      @modal-hidden="isShownRemoveTokenModal = false"
      @primary-click="removeTelegramToken"
    >
      <template slot="title">{{
        $t("settings.telegram_remove_token_title")
      }}</template>
      <template slot="content">
        <p>
          {{ $t("settings.telegram_remove_token_description") }}
        </p>
      </template>
      <template slot="secondary-button">{{
        core.$t("common.cancel")
      }}</template>
      <template slot="primary-button">{{
        $t("settings.telegram_remove_token")
      }}</template>
    </NsModal>
  </cv-grid>
</template>

<script>
import to from "await-to-js";
import { mapState } from "vuex";
import { CHAT_ID_PATTERN, TOKEN_PATTERN } from "../lib/telegram";
import TelegramChat from "@/components/TelegramChat.vue";
import {
  QueryParamService,
  UtilService,
  TaskService,
  IconService,
  PageTitleService,
} from "@nethserver/ns8-ui-lib";

// The fields that can be refused, in the order of the page, with their label
const FIELD_LABELS = {
  host: "settings.wazuh_fqdn",
  lets_encrypt: "apps_lets_encrypt.request_https_certificate",
  admin_password: "settings.admin_password",
  admin_password_confirm: "settings.admin_password_confirm",
  ldap_domain: "settings.ldap_domain",
  ldap_admin_group: "settings.ldap_admin_group",
  ldap_readonly_group: "settings.ldap_readonly_group",
  retention_days: "settings.retention_days",
  export_url: "settings.export_url",
  export_token: "settings.export_token",
  notify_recipients: "settings.notify_recipients",
  notify_sender: "settings.notify_sender",
  telegram_token: "settings.telegram_token",
  telegram_chat_id: "settings.telegram_chat_id",
};

export default {
  name: "Settings",
  mixins: [
    TaskService,
    IconService,
    UtilService,
    QueryParamService,
    PageTitleService,
  ],
  components: { TelegramChat },
  pageTitle() {
    return this.$t("settings.title") + " - " + this.appName;
  },
  data() {
    return {
      q: {
        page: "settings",
      },
      status: {},
      validationErrorDetails: [],
      isConfigLoaded: false,
      isSaveRefused: false,
      refusedFields: [],
      pointerPress: false,
      urlCheckInterval: null,
      host: "",
      configuredHost: "",
      agentsEnrolled: 0,
      adminPassword: "",
      adminPasswordValidation: null,
      focusPasswordField: { element: "" },
      isChangePassword: false,
      isLetsEncryptEnabled: false,
      isLetsEncryptCurrentlyEnabled: false,
      // Empty until the list of domains and the configuration are both loaded: NsComboBox
      // writes its label only when the value changes while the option already exists
      ldapDomain: "",
      configuredLdapDomain: null,
      ldapAdminGroup: "",
      ldapReadonlyGroup: "",
      domains: [],
      indexUnclassifiedEvents: false,
      retentionDays: 365,
      exportUrl: "",
      notifyEnabled: false,
      notifyRecipients: "",
      notifySender: "",
      notifyMinLevel: "medium",
      notifyLevels: ["low", "medium", "high", "critical"],
      smarthostEnabled: true,
      exportToken: "",
      exportTokenSet: false,
      telegramEnabled: false,
      telegramToken: "",
      telegramTokenSet: false,
      telegramAdminEnabled: false,
      telegramChatId: "",
      // Changed on each load: the chat field starts over with the saved chat
      telegramChatKey: 0,
      telegramRemoveToken: false,
      isShownRemoveTokenModal: false,
      loading: {
        getConfiguration: false,
        configureModule: false,
        getStatus: false,
        listUserDomains: false,
      },
      error: {
        admin_password: "",
        admin_password_confirm: "",
        ldap_domain: "",
        ldap_admin_group: "",
        ldap_readonly_group: "",
        retention_days: "",
        export_url: "",
        export_token: "",
        notify_recipients: "",
        notify_sender: "",
        telegram_token: "",
        telegram_chat_id: "",
        listUserDomains: "",
        getConfiguration: "",
        configureModule: "",
        host: "",
        lets_encrypt: "",
        getStatus: "",
      },
    };
  },
  watch: {
    // No admin chat without a bot to write to it
    telegramHasToken(hasToken) {
      if (!hasToken) {
        this.telegramAdminEnabled = false;
      }
    },
    adminPassword() {
      this.error.admin_password = "";
      this.error.admin_password_confirm = "";
    },
    isChangePassword() {
      this.adminPassword = "";
      this.error.admin_password = "";
      this.error.admin_password_confirm = "";
    },
  },
  computed: {
    ...mapState(["instanceName", "core", "appName"]),
    telegramHasToken() {
      return this.telegramTokenSet || !!this.telegramToken;
    },
    stillLoading() {
      return (
        this.loading.getConfiguration ||
        this.loading.configureModule ||
        this.loading.getStatus
      );
    },
    // The first configuration must choose the password, a later one may keep it
    isConfigured() {
      return this.configuredHost !== "";
    },
    isPasswordActive() {
      // Wait for the configuration: before it loads, every module looks unconfigured
      if (!this.isConfigLoaded) {
        return false;
      }
      return !this.isConfigured || this.isChangePassword;
    },
    isHostLocked() {
      // null means the API did not answer: lock too, the backend refuses the change anyway
      return this.isConfigured && this.agentsEnrolled !== 0;
    },
    hostHelperText() {
      if (!this.isConfigured) {
        return "";
      }
      if (this.isHostLocked) {
        return this.$t("settings.host_locked_helper");
      }
      return this.$t("settings.host_bound_helper");
    },
    passwordError() {
      // Same rules as the backend: Wazuh refuses other characters than these ones
      const value = this.adminPassword;
      if (value.length < 12 || value.length > 64) {
        return "settings.password_length";
      }
      if (!/^[A-Za-z0-9.,_+:@%^=~-]+$/.test(value)) {
        return "settings.password_characters";
      }
      if (
        !/[A-Z]/.test(value) ||
        !/[a-z]/.test(value) ||
        !/[0-9]/.test(value) ||
        !/[.,_+:@%^=~-]/.test(value)
      ) {
        return "settings.password_classes";
      }
      return "";
    },
    // Until then the domain field is empty, and a save would remove the saved domain
    isDomainListLoaded() {
      // The choice without a domain is always in the list
      return this.domains.length > 0;
    },
    isDomainChosen() {
      return this.ldapDomain !== "" && this.ldapDomain !== "-";
    },
    missingFields() {
      const missing = [];
      if (!this.host || !this.host.includes(".")) {
        missing.push(this.$t("settings.wazuh_fqdn"));
      }
      if (!this.adminPassword && this.isPasswordActive) {
        missing.push(this.$t("settings.admin_password"));
      }
      if (this.isDomainChosen && !this.ldapAdminGroup) {
        missing.push(this.$t("settings.ldap_admin_group"));
      }
      if (
        this.notifyEnabled &&
        (!this.recipientList.length ||
          this.recipientList.some((r) => !this.isEmail(r)))
      ) {
        missing.push(this.$t("settings.notify_recipients"));
      }
      if (this.exportUrl && !this.exportUrl.startsWith("https://")) {
        missing.push(this.$t("settings.export_url"));
      }
      return missing;
    },
    recipientList() {
      return this.notifyRecipients.split(/[\s,;]+/).filter((r) => r !== "");
    },
    isSaveDisabled() {
      return (
        this.stillLoading ||
        // Without the configuration a save would write the default values
        !this.isConfigLoaded ||
        !this.isDomainListLoaded ||
        this.missingFields.length > 0
      );
    },
  },
  created() {
    this.listUserDomains();
    this.getConfiguration();
    this.getStatus();
  },
  beforeRouteEnter(to, from, next) {
    next((vm) => {
      vm.watchQueryData(vm);
      vm.urlCheckInterval = vm.initUrlBindingForApp(vm, vm.q.page);
    });
  },
  beforeRouteLeave(to, from, next) {
    clearInterval(this.urlCheckInterval);
    next();
  },
  methods: {
    onAdminPasswordValidation(validation) {
      this.adminPasswordValidation = validation;
    },
    isEmail(value) {
      return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);
    },
    goToSmarthost() {
      this.core.$router.push("/settings/smarthost");
    },
    async listUserDomains() {
      this.loading.listUserDomains = true;
      this.error.listUserDomains = "";
      const taskAction = "list-user-domains";
      this.core.$root.$off(taskAction + "-aborted");
      this.core.$root.$once(
        taskAction + "-aborted",
        this.listUserDomainsAborted
      );
      this.core.$root.$off(taskAction + "-completed");
      this.core.$root.$once(
        taskAction + "-completed",
        this.listUserDomainsCompleted
      );
      const res = await to(
        this.createClusterTaskForApp({
          action: taskAction,
          extra: {
            title: this.$t("action." + taskAction),
            isNotificationHidden: true,
          },
        })
      );
      const err = res[0];
      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.listUserDomains = this.getErrorMessage(err);
        this.loading.listUserDomains = false;
      }
    },
    listUserDomainsAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.listUserDomains = this.$t("error.generic_error");
      this.loading.listUserDomains = false;
    },
    listUserDomainsCompleted(taskContext, taskResult) {
      const options = taskResult.output.domains.map((domain) => ({
        name: domain.name,
        label: domain.name,
        value: domain.name,
      }));
      options.unshift({
        name: "no_user_domain",
        label: this.$t("settings.no_user_domain"),
        value: "-",
      });
      this.domains = options;
      this.loading.listUserDomains = false;
      this.applyLdapDomain();
    },
    applyLdapDomain() {
      if (this.configuredLdapDomain !== null && this.domains.length) {
        this.ldapDomain = this.configuredLdapDomain;
      }
    },
    goToCertificates() {
      this.core.$router.push("/settings/tls-certificates");
    },
    async getStatus() {
      this.loading.getStatus = true;
      this.error.getStatus = "";
      const taskAction = "get-status";
      const eventId = this.getUuid();
      // register to task error
      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.getStatusAborted
      );
      // register to task completion
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.getStatusCompleted
      );
      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          extra: {
            title: this.$t("action." + taskAction),
            isNotificationHidden: true,
            eventId,
          },
        })
      );
      const err = res[0];
      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.getStatus = this.getErrorMessage(err);
        this.loading.getStatus = false;
        return;
      }
    },
    getStatusAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.getStatus = this.$t("error.generic_error");
      this.loading.getStatus = false;
    },
    getStatusCompleted(taskContext, taskResult) {
      this.status = taskResult.output;
      this.loading.getStatus = false;
    },
    async getConfiguration() {
      this.loading.getConfiguration = true;
      this.isConfigLoaded = false;
      this.error.getConfiguration = "";
      const taskAction = "get-configuration";
      const eventId = this.getUuid();

      // register to task error
      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.getConfigurationAborted
      );

      // register to task completion
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.getConfigurationCompleted
      );

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          extra: {
            title: this.$t("action." + taskAction),
            isNotificationHidden: true,
            eventId,
          },
        })
      );
      const err = res[0];

      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.getConfiguration = this.getErrorMessage(err);
        this.loading.getConfiguration = false;
        return;
      }
    },
    getConfigurationAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.getConfiguration = this.$t("error.generic_error");
      this.loading.getConfiguration = false;
    },
    getConfigurationCompleted(taskContext, taskResult) {
      const config = taskResult.output;
      this.host = config.host;
      this.configuredHost = config.host;
      this.agentsEnrolled = config.agents_enrolled;
      this.isLetsEncryptEnabled = config.lets_encrypt;
      this.isLetsEncryptCurrentlyEnabled = config.lets_encrypt;
      this.configuredLdapDomain =
        config.ldap_domain === "" ? "-" : config.ldap_domain;
      this.applyLdapDomain();
      this.ldapAdminGroup = config.ldap_admin_group;
      this.ldapReadonlyGroup = config.ldap_readonly_group || "";
      this.indexUnclassifiedEvents = config.index_unclassified_events;
      this.retentionDays = config.retention_days;
      this.exportUrl = config.export_url;
      this.notifyEnabled = config.notify_enabled;
      this.notifyRecipients = config.notify_recipients.join("\n");
      this.notifySender = config.notify_sender;
      this.notifyMinLevel = config.notify_min_level;
      this.smarthostEnabled = config.smarthost_enabled;
      this.exportTokenSet = config.export_token_set;
      this.exportToken = "";
      this.telegramEnabled = config.telegram_enabled;
      this.telegramAdminEnabled =
        config.telegram_admin_enabled && config.telegram_token_set;
      this.telegramChatId = config.telegram_chat_id;
      this.telegramTokenSet = config.telegram_token_set;
      this.telegramToken = "";
      this.telegramRemoveToken = false;
      this.telegramChatKey++;

      this.isConfigLoaded = true;
      this.loading.getConfiguration = false;
      this.focusElement("host");
    },
    // The focus of a press comes in the same task as its mouse down
    markPointerPress(event) {
      // A tap on Save must not stop the scroll to the refused field
      if (this.$refs.saveBar.contains(event.target)) {
        return;
      }
      this.pointerPress = true;
      setTimeout(() => {
        this.pointerPress = false;
      }, 0);
    },
    // The browser takes a field under the bar as visible and does not scroll to it.
    // A press must not scroll: the page would move before the release and the click would be lost
    keepFocusClear(event) {
      const field = event.target;
      const bar = this.$refs.saveBar;
      if (this.pointerPress || !bar || bar.contains(field)) {
        return;
      }
      // The error text under the field needs about 4rem
      const bottom = field.getBoundingClientRect().bottom + 64;
      if (bottom <= bar.getBoundingClientRect().top) {
        return;
      }
      // Unlike the focus itself, this honours scroll-margin-bottom
      field.scrollIntoView({ block: "nearest" });
      // A field taller than the free space keeps its top in view
      if (field.getBoundingClientRect().top < 0) {
        field.scrollIntoView({ block: "start" });
      }
    },
    fieldLabel(name) {
      const key = FIELD_LABELS[name];
      return name === "lets_encrypt" ? this.core.$t(key) : this.$t(key);
    },
    goToField(name) {
      if (name === "admin_password" || name === "admin_password_confirm") {
        this.focusPasswordField = {
          element:
            name === "admin_password" ? "newPassword" : "confirmPassword",
        };
      } else if (name === "lets_encrypt") {
        this.$nextTick(() => {
          this.$refs.certificateError.scrollIntoView({ block: "center" });
        });
      } else if (name === "host" && this.isHostLocked) {
        // A locked field cannot take the focus
        this.$nextTick(() => {
          this.$refs.host.$el.scrollIntoView({ block: "center" });
        });
      } else {
        this.focusElement(name);
      }
    },
    // Name the refused fields in the bar: they can be out of the screen
    showRefusedFields(names) {
      const refused = Object.keys(FIELD_LABELS).filter((name) =>
        names.includes(name)
      );
      this.isSaveRefused = true;
      this.refusedFields = refused.map((name) => this.fieldLabel(name));
      if (refused.length) {
        this.goToField(refused[0]);
      }
    },
    validateConfigureModule() {
      this.clearErrors(this);
      this.validationErrorDetails = [];
      this.isSaveRefused = false;
      this.refusedFields = [];
      const errors = {};
      if (!this.host) {
        errors.host = "common.required";
      }
      if (this.isPasswordActive) {
        const v = this.adminPasswordValidation;
        // The meter does not check the maximum length nor the allowed symbols
        const passwordError =
          v &&
          v.isLengthOk &&
          v.isLowercaseOk &&
          v.isUppercaseOk &&
          v.isNumberOk &&
          v.isSymbolOk
            ? this.passwordError
            : "settings.admin_password_too_weak";
        if (passwordError) {
          errors.admin_password = passwordError;
        } else if (!v.isEqualOk) {
          errors.admin_password_confirm = "settings.admin_password_mismatch";
        }
      }
      if (this.isDomainChosen && !this.ldapAdminGroup) {
        errors.ldap_admin_group = "common.required";
      }
      if (
        !Number.isInteger(this.retentionDays) ||
        this.retentionDays < 30 ||
        this.retentionDays > 3650
      ) {
        errors.retention_days = "settings.retention_days_range";
      }
      if (this.exportUrl && !this.exportUrl.startsWith("https://")) {
        errors.export_url = "settings.export_url_https";
      }
      if (
        this.notifyEnabled &&
        this.recipientList.some((r) => !this.isEmail(r))
      ) {
        errors.notify_recipients = "settings.notify_recipients_invalid";
      }
      if (
        this.notifyEnabled &&
        this.notifySender &&
        !this.isEmail(this.notifySender)
      ) {
        errors.notify_sender = "settings.notify_sender_invalid";
      }
      if (this.telegramToken && !TOKEN_PATTERN.test(this.telegramToken)) {
        errors.telegram_token = "settings.telegram_token_pattern";
      }
      if (
        this.telegramEnabled &&
        !this.telegramToken &&
        !this.telegramTokenSet
      ) {
        errors.telegram_token = "common.required";
      }
      if (
        this.telegramEnabled &&
        this.telegramAdminEnabled &&
        !CHAT_ID_PATTERN.test(this.telegramChatId)
      ) {
        errors.telegram_chat_id = this.telegramChatId
          ? "settings.telegram_chat_id_invalid"
          : "common.required";
      }
      const refused = Object.keys(errors);
      if (!refused.length) {
        return true;
      }
      Object.assign(this.error, errors);
      this.showRefusedFields(refused);
      return false;
    },
    configureModuleValidationFailed(validationErrors) {
      this.loading.configureModule = false;
      const refused = [];
      for (const validationError of validationErrors) {
        if (validationError.details) {
          // Only the certificate request has details, shown under its switch
          this.validationErrorDetails = validationError.details
            .split("\n")
            .filter((detail) => detail.trim() !== "");
          refused.push("lets_encrypt");
        } else {
          const param = validationError.parameter;
          this.error[param] = this.$t("settings." + validationError.error);
          refused.push(param);
        }
      }
      this.showRefusedFields(refused);
    },
    removeTelegramToken() {
      this.isShownRemoveTokenModal = false;
      // Without a token nothing could be sent: the bot switch goes off with it
      this.telegramRemoveToken = true;
      this.telegramEnabled = false;
      this.telegramToken = "";
      // The admin chat goes with the bot: the next token starts from an empty field
      this.telegramAdminEnabled = false;
      this.telegramChatId = "";
      this.configureModule();
    },
    async configureModule() {
      this.error.test_imap = false;
      this.error.test_smtp = false;
      const isValidationOk = this.validateConfigureModule();
      if (!isValidationOk) {
        return;
      }

      this.loading.configureModule = true;
      const taskAction = "configure-module";
      const eventId = this.getUuid();

      // register to task error
      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.configureModuleAborted
      );

      // register to task validation
      this.core.$root.$once(
        `${taskAction}-validation-failed-${eventId}`,
        this.configureModuleValidationFailed
      );

      // register to task completion
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.configureModuleCompleted
      );
      const data = {
        host: this.host,
        lets_encrypt: this.isLetsEncryptEnabled,
        ldap_domain: this.ldapDomain === "-" ? "" : this.ldapDomain,
        ldap_admin_group: this.ldapDomain === "-" ? "" : this.ldapAdminGroup,
        ldap_readonly_group:
          this.ldapDomain === "-" ? "" : this.ldapReadonlyGroup,
        index_unclassified_events: this.indexUnclassifiedEvents,
        retention_days: this.retentionDays,
        export_url: this.exportUrl,
        notify_enabled: this.notifyEnabled,
        // While the emails are off the fields are hidden: keep only what the backend accepts
        notify_recipients: [
          ...new Set(this.recipientList.filter((r) => this.isEmail(r))),
        ],
        notify_sender: this.isEmail(this.notifySender) ? this.notifySender : "",
        notify_min_level: this.notifyMinLevel,
        telegram_enabled: this.telegramEnabled,
        telegram_admin_enabled: this.telegramAdminEnabled,
        // While Telegram is off the field is hidden: keep only what the backend accepts
        telegram_chat_id: CHAT_ID_PATTERN.test(this.telegramChatId)
          ? this.telegramChatId
          : "",
      };
      // Without a new password the backend keeps the current one
      if (this.isPasswordActive) {
        data.admin_password = this.adminPassword;
      }
      // Only send the token when typed, an empty one would remove the stored token
      if (this.exportToken) {
        data.export_token = this.exportToken;
      } else if (!this.exportUrl) {
        data.export_token = "";
      }
      // Same for the bot token: turning Telegram off keeps it for later
      if (this.telegramToken) {
        data.telegram_token = this.telegramToken;
      } else if (this.telegramRemoveToken) {
        data.telegram_token = "";
      }
      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data,
          extra: {
            title: this.$t("settings.instance_configuration", {
              instance: this.instanceName,
            }),
            description: this.$t("settings.configuring"),
            eventId,
          },
        })
      );
      const err = res[0];

      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.configureModule = this.getErrorMessage(err);
        this.loading.configureModule = false;
        return;
      }
    },
    configureModuleAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.configureModule = this.$t("error.generic_error");
      this.loading.configureModule = false;
    },
    configureModuleCompleted() {
      this.loading.configureModule = false;
      // Do not keep the password in the page once it is applied
      this.adminPassword = "";
      this.isChangePassword = false;

      // reload configuration
      this.getConfiguration();
    },
  },
};
</script>

<style scoped lang="scss">
@import "../styles/carbon-utils";
.mg-bottom {
  margin-bottom: $spacing-06;
}

.token-row {
  display: flex;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: $spacing-05;
}

.token-field {
  flex: 0 1 20rem;
}

// Level with the field, not with its label or its error below
.side-button {
  margin-top: $spacing-06;
}

.field-helper {
  margin-top: $spacing-03;
  font-size: 0.75rem;
  color: $text-02;
}

.maxwidth {
  max-width: 38rem;
}

.settings-section {
  display: flex;
  flex-wrap: wrap;
  gap: $spacing-05 $spacing-09;
  margin-bottom: $spacing-07;
  padding: $spacing-07;
}

.section-intro {
  // Same width in every tile: a long title wraps instead of widening the column
  flex: 0 1 15rem;
  min-width: 0;
  overflow-wrap: break-word;
  hyphens: auto;

  h3 {
    margin-bottom: $spacing-03;
  }

  p {
    color: $text-02;
  }
}

.section-body {
  flex: 999 1 30rem;
  min-width: 0;
}

.save-bar {
  position: sticky;
  bottom: 0;
  z-index: 1;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: $spacing-05;
  padding: $spacing-05 $spacing-07;
  background-color: $ui-02;
  border-top: 1px solid $ui-03;
}

.save-helper {
  flex: 1 1 15rem;
  margin: 0;
}

.save-bar .save-error {
  flex: 1 1 20rem;
  max-width: none;
  // The notification style has a bottom margin of its own
  margin: 0;
}

// Carbon gives a notification 18rem at least: too wide for a phone
.settings-form ::v-deep .bx--inline-notification {
  min-width: 0;
}

// Without it the browser sees a field under the bar as visible and does not scroll
.settings-form ::v-deep * {
  scroll-margin-bottom: 10rem;
}

// The bar is higher on a phone while the error shows
.settings-form.save-failed ::v-deep * {
  scroll-margin-bottom: 17rem;
}

.settings-form .save-bar ::v-deep * {
  scroll-margin-bottom: 0;
}

@media (max-width: 41.98rem) {
  .settings-section,
  .save-bar {
    padding: $spacing-05;
  }
}
</style>
