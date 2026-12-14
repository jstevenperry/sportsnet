/*
 * Copyright 2015-2021, James Steven Perry. All rights reserved.
 */

package com.jstevenperry.sportsnet.nba.service.plugins;

import com.jstevenperry.sportsnet.framework.model.NetworkRunnerPluginOutputType;
import com.jstevenperry.sportsnet.framework.persistence.SeasonDataDao;
import com.jstevenperry.sportsnet.nba.model.NbaSeasonData;
import org.springframework.beans.factory.annotation.Qualifier;

public class NbaPlayoffPlugin2023 extends NbaTournamentRunnerPlugin {

    public NbaPlayoffPlugin2023(@Qualifier("nbaSeasonDataDao") final SeasonDataDao<NbaSeasonData> seasonDataDao) {
        super(seasonDataDao);
    }

    @Override
    public Integer getTournamentYear() {
        return 2023;
    }

    @Override
    public String getTournamentYearForDisplay() {
        return "2023-24";
    }

    @Override
    public NetworkRunnerPluginOutputType getOutputType() {
        return NetworkRunnerPluginOutputType.TEAM_RANKING;
    }

}
